from __future__ import annotations

import asyncio
import hashlib
import io
import json
import secrets
import threading
import warnings
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from langsmith import tracing_context
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select, update
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.config import Settings, get_settings
from backend.app.consultation.graph import create_graph
from backend.app.consultation.privacy import redact, retrieval_query, urgent_symptoms
from backend.app.db import (
    Analysis,
    Case,
    Conversation,
    Feedback,
    Message,
    Run,
    make_database,
)
from backend.app.domain import (
    DISEASE_NAMES_ZH,
    GRAPH_EDGES,
    GRAPH_LABELS_ZH,
    GRAPH_NODES,
    LABELS,
    graph_neighbors,
)
from backend.app.imaging import assess_image_quality
from backend.app.migrations import upgrade_database
from backend.app.schemas import (
    ConsultInput,
    ConversationInput,
    FeedbackInput,
    SearchInput,
)
from backend.app.services.inference import InferenceService, InferenceUnavailable
from backend.app.services.retrieval import RetrievalService
from utils.multimodal import build_ai_consult_multimodal_context


def fail(status: int, message: str):
    raise HTTPException(status_code=status, detail=message)


def serialize_case(case):
    return {
        "id": case.id,
        "title": case.title,
        "created_at": case.created_at,
        "quality": case.quality,
        "images": {eye: f"/api/v1/cases/{case.id}/images/{eye}" for eye in case.images},
    }


def serialize_analysis(analysis):
    return {
        "id": analysis.id,
        "case_id": analysis.case_id,
        "created_at": analysis.created_at,
        "result": analysis.result,
        "cams": {label: f"/api/v1/analyses/{analysis.id}/cam/{label}" for label in analysis.cams},
    }


def create_app(settings: Settings | None = None, inference=None, retrieval=None, generate=None):
    settings = settings or get_settings()
    engine, sessions = make_database(settings)
    media = settings.data_dir / "media"
    media.mkdir(parents=True, exist_ok=True)
    inference = inference or InferenceService(settings)
    retrieval = retrieval or RetrievalService(settings)
    conversation_locks: dict[str, asyncio.Lock] = {}
    index_lock = asyncio.Lock()
    cam_lock = threading.Lock()
    graph = create_graph(retrieval, settings, generate)

    @asynccontextmanager
    async def lifespan(app):
        await run_in_threadpool(upgrade_database, settings)
        # Interrupted process runs never remain permanently "running" after restart.
        with sessions.begin() as session:
            session.execute(
                update(Run)
                .where(Run.status == "running")
                .values(status="interrupted", error="请求已中断")
            )
        yield
        engine.dispose()

    app = FastAPI(title="RetinaScope", version="2.0.0", lifespan=lifespan)
    app.state.settings, app.state.sessions, app.state.inference = settings, sessions, inference
    app.state.retrieval, app.state.graph = retrieval, graph
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if (
            request.method != "OPTIONS"
            and request.url.path.startswith("/api/")
            and request.url.path != "/api/v1/health"
        ):
            origin = request.headers.get("origin")
            if (
                origin
                and origin not in settings.allowed_origins
                and origin != str(request.base_url).rstrip("/")
            ):
                return JSONResponse({"detail": "来源不受信任"}, status_code=403)
            key = settings.api_key.get_secret_value()
            if key and not secrets.compare_digest(request.headers.get("x-api-key", ""), key):
                return JSONResponse({"detail": "访问凭证无效"}, status_code=401)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(InferenceUnavailable)
    async def unavailable(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    def get_case(session, case_id):
        case = session.get(Case, case_id)
        if case is None:
            fail(404, "病例不存在")
        return case

    def get_analysis(session, analysis_id):
        row = session.get(Analysis, analysis_id)
        if row is None:
            fail(404, "分析不存在")
        return row

    def get_conversation(session, conversation_id):
        row = session.get(Conversation, conversation_id)
        if row is None:
            fail(404, "会话不存在")
        return row

    def media_path(filename):
        path = (media / filename).resolve()
        if path.parent != media.resolve() or not path.is_file():
            fail(404, "影像不存在")
        return path

    async def read_image(upload):
        data = await upload.read(settings.max_upload_bytes + 1)
        await upload.close()
        if len(data) > settings.max_upload_bytes:
            fail(413, "图像过大")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as raw:
                    if raw.format not in {"PNG", "JPEG"}:
                        fail(415, "仅支持 JPG 和 PNG")
                    if raw.width * raw.height > settings.max_image_pixels:
                        fail(413, "图像分辨率过高")
                    raw.load()
                    image = raw.convert("RGB")
                    image.info.clear()  # Do not retain patient/device EXIF metadata.
                    return image
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ):
            fail(415, "图像无效")

    async def save_case(left, right, title):
        images = {"left": left, "right": right}
        names, quality, written = {}, {}, []
        try:
            for eye, image in images.items():
                name = f"{uuid4().hex}.png"
                path = media / name
                await run_in_threadpool(image.save, path, format="PNG")
                written.append(path)
                names[eye] = name
                quality[eye] = await run_in_threadpool(assess_image_quality, image)
            with sessions.begin() as session:
                case = Case(title=title[:120], images=names, quality=quality)
                session.add(case)
                session.flush()
                result = serialize_case(case)
            return result
        except BaseException:
            for path in written:
                path.unlink(missing_ok=True)
            raise

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "version": "2.0.0"}

    @app.get("/api/v1/capabilities")
    def capabilities():
        return {
            "inference": {"available": inference.available(), "device": settings.device},
            "retrieval": retrieval.status(),
            "generation": {
                "configured": bool(settings.deepseek_api_key.get_secret_value()),
                "provider": "deepseek",
                "model": settings.deepseek_model,
            },
            "samples": settings.samples_dir.is_dir(),
        }

    @app.get("/api/v1/cases")
    def list_cases(offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
        with sessions() as session:
            rows = session.scalars(
                select(Case).order_by(Case.created_at.desc()).offset(offset).limit(limit)
            ).all()
            return {
                "items": [serialize_case(row) for row in rows],
                "total": session.scalar(select(func.count()).select_from(Case)),
            }

    @app.post("/api/v1/cases", status_code=201)
    async def upload_case(
        left: Annotated[UploadFile, File()],
        right: Annotated[UploadFile, File()],
        title: Annotated[str, Form(max_length=120)] = "",
    ):
        a, b = await read_image(left), await read_image(right)
        return await save_case(a, b, title)

    @app.get("/api/v1/cases/{case_id}")
    def case_detail(case_id: str):
        with sessions() as session:
            case = get_case(session, case_id)
            analyses = session.scalars(
                select(Analysis)
                .where(Analysis.case_id == case_id)
                .order_by(Analysis.created_at.desc())
            ).all()
            return {
                **serialize_case(case),
                "analyses": [serialize_analysis(row) for row in analyses],
            }

    @app.get("/api/v1/cases/{case_id}/images/{eye}")
    def get_image(case_id: str, eye: str):
        with sessions() as session:
            case = get_case(session, case_id)
            if eye not in {"left", "right"} or eye not in case.images:
                fail(404, "影像不存在")
            return FileResponse(media_path(case.images[eye]), media_type="image/png")

    @app.get("/api/v1/samples")
    def samples(offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
        items = [
            p.name.removesuffix("_left.jpg")
            for p in sorted(settings.samples_dir.glob("*_left.jpg"))
            if p.with_name(p.name.replace("_left.jpg", "_right.jpg")).is_file()
        ]
        return {"items": items[offset : offset + limit], "total": len(items)}

    @app.post("/api/v1/samples/{sample_id}/import", status_code=201)
    async def import_sample(sample_id: str):
        if not sample_id.replace("-", "").replace("_", "").isalnum() or len(sample_id) > 120:
            fail(400, "样例编号无效")
        base = settings.samples_dir.resolve()
        paths = [base / f"{sample_id}_{eye}.jpg" for eye in ("left", "right")]
        if any(p.resolve().parent != base or not p.is_file() for p in paths):
            fail(404, "样例不存在")
        images = []
        for path in paths:
            if path.stat().st_size > settings.max_upload_bytes:
                fail(413, "图像过大")
            with path.open("rb") as handle:
                images.append(
                    await read_image(UploadFile(file=io.BytesIO(handle.read()), filename=path.name))
                )
        # Do not persist or send the dataset identifier as a patient identifier.
        return await save_case(*images, "本地样例")

    @app.post("/api/v1/cases/{case_id}/analyses", status_code=201)
    async def analyze(case_id: str):
        with sessions() as session:
            case = get_case(session, case_id)
            paths = [media_path(case.images[eye]) for eye in ("left", "right")]
        try:
            result = await run_in_threadpool(inference.predict, *paths)
        except InferenceUnavailable:
            raise
        except (RuntimeError, ValueError):
            fail(503, "模型与配置不兼容")
        with sessions.begin() as session:
            row = Analysis(case_id=case_id, result=result)
            session.add(row)
            session.flush()
            return serialize_analysis(row)

    @app.get("/api/v1/analyses/{analysis_id}")
    def analysis_detail(analysis_id: str):
        with sessions() as session:
            return serialize_analysis(get_analysis(session, analysis_id))

    @app.post("/api/v1/analyses/{analysis_id}/cam/{label}")
    async def create_cam(analysis_id: str, label: str):
        if label not in LABELS:
            fail(422, "标签无效")

        # Single-worker application: serialize check/generate/publish, not just
        # inference. Cancellation cannot release the lock before file publication.
        def generate_cam():
            with cam_lock:
                with sessions() as session:
                    analysis = get_analysis(session, analysis_id)
                    existing = analysis.cams.get(label)
                    if existing:
                        try:
                            with Image.open(media / existing) as cached:
                                if cached.format != "PNG":
                                    raise ValueError("Invalid CAM format")
                                cached.verify()
                            return
                        except (OSError, ValueError):
                            pass  # Missing/corrupt cache is regenerated.
                    case = get_case(session, analysis.case_id)
                    paths = [media_path(case.images[eye]) for eye in ("left", "right")]
                    version = analysis.result["model_version"]
                filename = uuid4().hex + ".png"
                output = media / filename
                try:
                    inference.cam(*paths, label, output, expected_version=version)
                    with Image.open(output) as generated:
                        if generated.format != "PNG":
                            raise ValueError("Invalid CAM output")
                        generated.verify()
                    with sessions.begin() as session:
                        row = get_analysis(session, analysis_id)
                        row.cams = {**row.cams, label: filename}
                except BaseException:
                    output.unlink(missing_ok=True)
                    raise
                # Only retire an obsolete cache after the new DB reference commits.
                if existing:
                    try:
                        (media / existing).unlink(missing_ok=True)
                    except OSError:
                        pass  # Offline maintenance can retire this unreferenced file.

        await run_in_threadpool(generate_cam)
        return {"url": f"/api/v1/analyses/{analysis_id}/cam/{label}"}

    @app.get("/api/v1/analyses/{analysis_id}/cam/{label}")
    def read_cam(analysis_id: str, label: str):
        with sessions() as session:
            row = get_analysis(session, analysis_id)
            if label not in row.cams:
                fail(404, "热力图不存在")
            return FileResponse(media_path(row.cams[label]), media_type="image/png")

    @app.get("/api/v1/graph")
    def medical_graph(analysis_id: str | None = None):
        active = []
        if analysis_id:
            with sessions() as session:
                result = get_analysis(session, analysis_id).result
                active = [
                    label
                    for label, positive in zip(LABELS, result["preds"], strict=True)
                    if positive
                ]
        return {
            "nodes": [
                {
                    **node,
                    "active": node.get("label_code") in active,
                    "label": DISEASE_NAMES_ZH.get(
                        node.get("label_code"), GRAPH_LABELS_ZH.get(node["id"], node["label"])
                    ),
                }
                for node in GRAPH_NODES
            ],
            "edges": [{"source": a, "target": b} for a, b in GRAPH_EDGES],
        }

    @app.post("/api/v1/feedback", status_code=201)
    def feedback(body: FeedbackInput):
        with sessions.begin() as session:
            analysis = get_analysis(session, body.analysis_id)
            row = Feedback(**body.model_dump(), result=analysis.result)
            session.add(row)
            session.flush()
            return {"id": row.id}

    @app.get("/api/v1/reviews")
    def reviews(
        label: str | None = None,
        flagged: bool | None = None,
        incorrect: bool = False,
        min_probability: float = Query(0, ge=0, le=1),
        order: str = Query("newest", pattern="^(newest|oldest)$"),
        offset: int = Query(0, ge=0),
        limit: int = Query(30, ge=1, le=100),
    ):
        if label and label not in LABELS:
            fail(422, "标签无效")
        with sessions() as session:
            statement = select(Feedback)
            if flagged is not None:
                statement = statement.where(Feedback.flagged == flagged)
            if incorrect:
                statement = statement.where(Feedback.correct.is_(False))
            if label:
                index = LABELS.index(label)
                statement = statement.where(
                    Feedback.result["preds"][index].as_integer() == 1,
                    Feedback.result["probs"][index].as_float() >= min_probability,
                )
            statement = statement.order_by(
                Feedback.created_at.asc() if order == "oldest" else Feedback.created_at.desc()
            )
            total = session.scalar(select(func.count()).select_from(statement.subquery()))
            rows = session.scalars(statement.offset(offset).limit(limit)).all()
            return {
                "total": total,
                "items": [
                    {
                        "id": r.id,
                        "analysis_id": r.analysis_id,
                        "created_at": r.created_at,
                        "correct": r.correct,
                        "flagged": r.flagged,
                        "confidence": r.confidence,
                        "comment": r.comment,
                        "result": r.result,
                    }
                    for r in rows
                ],
            }

    @app.get("/api/v1/knowledge/status")
    def knowledge_status():
        return retrieval.status()

    @app.post("/api/v1/knowledge/search")
    async def search(body: SearchInput):
        return await run_in_threadpool(retrieval.search, body.query, body.limit)

    @app.post("/api/v1/knowledge/rebuild")
    async def rebuild():
        if index_lock.locked():
            fail(409, "索引正在更新")
        async with index_lock:
            try:
                return await run_in_threadpool(retrieval.rebuild, False)
            except (ImportError, OSError, ValueError):
                fail(503, "本地嵌入模型未就绪")

    @app.post("/api/v1/conversations", status_code=201)
    def create_conversation(body: ConversationInput):
        with sessions.begin() as session:
            if body.case_id:
                get_case(session, body.case_id)
            if body.analysis_id and get_analysis(session, body.analysis_id).case_id != body.case_id:
                fail(409, "分析与病例不匹配")
            row = Conversation(**body.model_dump())
            session.add(row)
            session.flush()
            return {"id": row.id, "case_id": row.case_id, "analysis_id": row.analysis_id}

    def conversation_data(session, row):
        rows = session.scalars(
            select(Message)
            .where(Message.conversation_id == row.id)
            .order_by(Message.created_at, Message.id)
        ).all()
        return {
            "id": row.id,
            "case_id": row.case_id,
            "analysis_id": row.analysis_id,
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "evidence": m.evidence,
                    "created_at": m.created_at,
                    "metadata": m.metadata_json,
                }
                for m in rows
            ],
        }

    @app.get("/api/v1/conversations/{conversation_id}")
    def conversation_detail(conversation_id: str):
        with sessions() as session:
            return conversation_data(session, get_conversation(session, conversation_id))

    @app.delete("/api/v1/conversations/{conversation_id}/messages", status_code=204)
    async def clear_conversation(conversation_id: str):
        lock = conversation_locks.setdefault(conversation_id, asyncio.Lock())
        if lock.locked():
            fail(409, "会话正在生成")
        async with lock:
            with sessions.begin() as session:
                get_conversation(session, conversation_id)
                for cls in (Message, Run):
                    for row in session.scalars(
                        select(cls).where(cls.conversation_id == conversation_id)
                    ).all():
                        session.delete(row)
        return Response(status_code=204)

    @app.get("/api/v1/conversations/{conversation_id}/export")
    def export(conversation_id: str, format: str = Query("json", pattern="^(json|txt)$")):
        with sessions() as session:
            data = conversation_data(session, get_conversation(session, conversation_id))
        if format == "json":
            text, mime = json.dumps(data, ensure_ascii=False, indent=2), "application/json"
        else:
            parts = []
            for message in data["messages"]:
                parts.append(
                    f"{'提问' if message['role'] == 'user' else '回答'}\n{message['content']}"
                )
                parts.extend(
                    f"[{e['reference']}] {e['source']} ({e['citation_id']})"
                    for e in message["evidence"]
                )
            text, mime = "\n\n".join(parts), "text/plain"
        return Response(
            text,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="retinascope-conversation.{format}"'
            },
        )

    @app.post("/api/v1/conversations/{conversation_id}/stream")
    async def consult(conversation_id: str, body: ConsultInput, request: Request):
        lock = conversation_locks.setdefault(conversation_id, asyncio.Lock())
        if lock.locked():
            fail(409, "会话正在生成")
        urgent = bool(urgent_symptoms(body.symptoms + "，" + body.findings + "，" + body.question))
        if not urgent:
            if not body.cloud_consent:
                fail(403, "云端数据授权未确认")
            if not settings.deepseek_api_key.get_secret_value() and generate is None:
                fail(503, "DeepSeek 未配置")
        await lock.acquire()
        try:
            fingerprint = hashlib.sha256(
                json.dumps(body.model_dump(), sort_keys=True).encode()
            ).hexdigest()
            with sessions.begin() as session:
                row = get_conversation(session, conversation_id)
                history = conversation_data(session, row)["messages"]
                previous = session.scalar(
                    select(Run).where(
                        Run.conversation_id == conversation_id, Run.request_id == body.request_id
                    )
                )
                if previous and previous.input_hash != fingerprint:
                    fail(409, "请求编号已用于其他内容")
                if previous:
                    replay = {
                        "id": previous.id,
                        "status": previous.status,
                        "answer": previous.answer,
                        "evidence": previous.evidence,
                        "error": previous.error,
                    }
                else:
                    run = Run(
                        conversation_id=conversation_id,
                        request_id=body.request_id,
                        input_hash=fingerprint,
                    )
                    session.add(run)
                    session.flush()
                    replay = {"id": run.id, "status": "new"}
                probs, preds = {}, {}
                if row.analysis_id:
                    analysis = get_analysis(session, row.analysis_id)
                    probs = dict(zip(LABELS, analysis.result["probs"], strict=True))
                    preds = dict(zip(LABELS, analysis.result["preds"], strict=True))
                context = build_ai_consult_multimodal_context(
                    active_predictions=preds,
                    active_probabilities=probs,
                    patient_meta={},
                    disease_names=DISEASE_NAMES_ZH,
                    graph_neighbors={label: graph_neighbors(label) for label in LABELS},
                    form_age=body.age,
                    form_sex=body.sex,
                    patient_history=redact(body.history),
                    symptoms=redact(body.symptoms),
                    additional_info=redact(body.findings),
                )
                query = retrieval_query(
                    body.question,
                    body.symptoms,
                    body.history,
                    body.findings,
                    [label for label, value in preds.items() if value],
                    DISEASE_NAMES_ZH,
                    chat_history=history,
                )
        except BaseException:
            lock.release()
            raise

        async def stream():
            complete = False
            sequence = 0

            def event(kind, payload):
                nonlocal sequence
                sequence += 1
                return f"id: {sequence}\nevent: {kind}\ndata: {json.dumps({'run_id': replay['id'], **payload}, ensure_ascii=False)}\n\n"

            try:
                if replay["status"] != "new":
                    if replay["status"] == "completed":
                        yield event("evidence", {"results": replay["evidence"]})
                        yield event("done", {"answer": replay["answer"], "replayed": True})
                    else:
                        yield event(
                            "error", {"message": replay.get("error") or "请求未完成，请重新发送"}
                        )
                    complete = True
                    return
                yield event("status", {"stage": "processing"})

                async def invoke_private_graph():
                    # A developer's LangSmith tracing environment must not export medical data.
                    with tracing_context(enabled=False):
                        return await graph.ainvoke(
                            {
                                "question": body.question,
                                "symptoms": body.symptoms + "，" + body.findings,
                                "query": query,
                                "context": context,
                                "history": history,
                            }
                        )

                task = asyncio.create_task(invoke_private_graph())
                try:
                    async with asyncio.timeout(settings.consult_timeout_seconds):
                        while not task.done():
                            done, _ = await asyncio.wait({task}, timeout=0.25)
                            if await request.is_disconnected():
                                raise asyncio.CancelledError
                            if not done:
                                # Keepalive avoids proxy timeouts without leaking generation drafts.
                                if sequence == 1:
                                    yield ": processing\n\n"
                        result = task.result()
                finally:
                    if not task.done():
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass
                evidence = result.get("evidence", [])
                answer = result["answer"]
                with sessions.begin() as session:
                    run = session.get(Run, replay["id"])
                    run.status, run.answer, run.evidence = "completed", answer, evidence
                    session.add(
                        Message(conversation_id=conversation_id, role="user", content=body.question)
                    )
                    session.flush()
                    session.add(
                        Message(
                            conversation_id=conversation_id,
                            role="assistant",
                            content=answer,
                            evidence=evidence,
                            metadata_json={
                                "retrieval_mode": result.get("retrieval_mode", "none"),
                                "validation": result["validation"],
                                "trace": result["trace"],
                                "cloud_consent": body.cloud_consent,
                            },
                        )
                    )
                complete = True
                yield event(
                    "evidence", {"results": evidence, "mode": result.get("retrieval_mode", "none")}
                )
                for start in range(0, len(answer), 80):
                    yield event("delta", {"text": answer[start : start + 80]})
                yield event("done", {"answer": answer, "validation": result["validation"]})
            except asyncio.CancelledError:
                raise
            except Exception:
                with sessions.begin() as session:
                    run = session.get(Run, replay["id"])
                    run.status, run.error = "failed", "生成失败，请稍后重试"
                yield event("error", {"message": "生成失败，请稍后重试"})
            finally:
                if not complete and replay["status"] == "new":
                    with sessions.begin() as session:
                        run = session.get(Run, replay["id"])
                        if run and run.status == "running":
                            run.status, run.error = "cancelled", "请求已取消"
                lock.release()

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
        )

    return app


# Factory mode avoids creating private runtime directories merely by importing tests.
# uvicorn backend.app.main:create_app --factory --host 127.0.0.1
