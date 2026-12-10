import io
import json

from fastapi.testclient import TestClient
from PIL import Image

from backend.app.consultation.graph import DISCLAIMER
from backend.app.main import create_app


def image_bytes(color="black"):
    target = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(target, format="PNG")
    return target.getvalue()


def upload(client):
    response = client.post(
        "/api/v1/cases",
        files={
            "left": ("a.png", image_bytes(), "image/png"),
            "right": ("b.png", image_bytes("white"), "image/png"),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def conversation(client, **kwargs):
    response = client.post("/api/v1/conversations", json=kwargs)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def body(**kwargs):
    return {
        "request_id": "req-one",
        "question": "青光眼需要哪些检查",
        "cloud_consent": True,
        **kwargs,
    }


def events(response):
    return [
        (chunk.splitlines()[1][7:], json.loads(chunk.splitlines()[2][6:]))
        for chunk in response.text.split("\n\n")
        if chunk.startswith("id:")
    ]


def test_case_analysis_cam_feedback_review(client):
    case = upload(client)
    assert set(case["quality"]) == {"left", "right"}
    assert client.get(case["images"]["left"]).headers["content-type"] == "image/png"
    assert client.get("/api/v1/cases").json()["total"] == 1
    response = client.post(f"/api/v1/cases/{case['id']}/analyses")
    assert response.status_code == 201
    analysis = response.json()
    assert analysis["result"]["scope"] == "merged_binocular"
    response = client.post(f"/api/v1/analyses/{analysis['id']}/cam/D")
    assert response.status_code == 200
    assert client.get(response.json()["url"]).status_code == 200
    assert client.post(f"/api/v1/analyses/{analysis['id']}/cam/NO").status_code == 422
    assert (
        client.post(
            "/api/v1/feedback",
            json={
                "analysis_id": analysis["id"],
                "correct": False,
                "flagged": True,
                "confidence": 3,
                "comment": "复查",
            },
        ).status_code
        == 201
    )
    queue = client.get(
        "/api/v1/reviews?label=D&incorrect=true&flagged=true&min_probability=0.7"
    ).json()
    assert queue["total"] == 1
    assert client.get("/api/v1/reviews?label=G").json()["total"] == 0
    assert client.get("/api/v1/reviews?label=D&min_probability=0.9").json()["total"] == 0
    assert any(
        n["active"]
        for n in client.get("/api/v1/graph?analysis_id=" + analysis["id"]).json()["nodes"]
    )


def test_upload_limits_validation_and_scopes(client):
    assert (
        client.post(
            "/api/v1/cases",
            files={"left": ("a.png", b"not-an-image"), "right": ("b.png", image_bytes())},
        ).status_code
        == 415
    )
    client.app.state.settings.max_upload_bytes = 20
    assert (
        client.post(
            "/api/v1/cases",
            files={"left": ("a.png", image_bytes()), "right": ("b.png", image_bytes())},
        ).status_code
        == 413
    )
    client.app.state.settings.max_upload_bytes = 1024 * 1024
    a, b = upload(client), upload(client)
    analysis = client.post(f"/api/v1/cases/{a['id']}/analyses").json()
    assert (
        client.post(
            "/api/v1/conversations", json={"case_id": b["id"], "analysis_id": analysis["id"]}
        ).status_code
        == 409
    )
    assert (
        client.post("/api/v1/conversations", json={"analysis_id": analysis["id"]}).status_code
        == 422
    )
    assert client.get(f"/api/v1/cases/{a['id']}/images/no").status_code == 404
    assert client.post("/api/v1/samples/..%5Cprivate/import").status_code == 400
    assert (
        client.post(
            "/api/v1/feedback", json={"analysis_id": "missing", "correct": True}
        ).status_code
        == 404
    )


def test_missing_model_no_fake_prediction(settings):
    with TestClient(create_app(settings)) as client:
        case = upload(client)
        assert client.get("/api/v1/capabilities").json()["inference"]["available"] is False
        response = client.post(f"/api/v1/cases/{case['id']}/analyses")
        assert response.status_code == 503
        assert client.get("/api/v1/cases/" + case["id"]).json()["analyses"] == []
        cid = conversation(client)
        assert client.post(f"/api/v1/conversations/{cid}/stream", json=body()).status_code == 503
        # Urgent guidance is local even with no consent/key.
        response = client.post(
            f"/api/v1/conversations/{cid}/stream",
            json=body(question="突然视力下降", cloud_consent=False),
        )
        assert response.status_code == 200
        assert "立即前往眼科急诊" in response.text


def test_consult_stream_persistence_idempotence_export_and_isolation(client):
    cid = conversation(client)
    response = client.post(f"/api/v1/conversations/{cid}/stream", json=body())
    assert response.status_code == 200, response.text
    output = events(response)
    answer = next(data["answer"] for name, data in output if name == "done")
    assert "".join(data["text"] for name, data in output if name == "delta") == answer
    assert DISCLAIMER in answer
    data = client.get(f"/api/v1/conversations/{cid}").json()
    assert len(data["messages"]) == 2
    assert data["messages"][-1]["content"] == answer
    assert data["messages"][-1]["metadata"]["trace"] == [
        "validate",
        "safety",
        "retrieve",
        "generate",
        "validate_answer",
    ]
    assert (
        client.get(f"/api/v1/conversations/{cid}/export?format=json").json()["messages"][-1][
            "content"
        ]
        == answer
    )
    assert answer in client.get(f"/api/v1/conversations/{cid}/export?format=txt").text
    replay = client.post(f"/api/v1/conversations/{cid}/stream", json=body())
    assert any(data.get("replayed") for name, data in events(replay) if name == "done")
    assert len(client.get(f"/api/v1/conversations/{cid}").json()["messages"]) == 2
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/stream", json=body(question="不同问题")
        ).status_code
        == 409
    )
    other = conversation(client)
    assert not client.get(f"/api/v1/conversations/{other}").json()["messages"]
    assert client.delete(f"/api/v1/conversations/{cid}/messages").status_code == 204
    assert not client.get(f"/api/v1/conversations/{cid}").json()["messages"]


def test_consent_and_auth(client, settings):
    cid = conversation(client)
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/stream", json=body(cloud_consent=False)
        ).status_code
        == 403
    )
    secured = settings.model_copy(
        update={
            "data_dir": settings.data_dir / "auth",
            "api_key": __import__("pydantic").SecretStr("test-secret"),
        }
    )
    with TestClient(create_app(secured)) as other:
        assert other.get("/api/v1/health").status_code == 200
        assert other.get("/api/v1/cases").status_code == 401
        assert other.get("/api/v1/cases", headers={"X-API-Key": "test-secret"}).status_code == 200
        assert (
            other.get("/api/v1/cases", headers={"X-API-Key": "test-secret"}).headers[
                "cache-control"
            ]
            == "no-store"
        )


def test_provider_error_does_not_leak_or_persist_failed_message(settings):
    from .conftest import FakeRetrieval

    async def broken(messages):
        raise RuntimeError("secret-key-should-not-leak")

    with TestClient(create_app(settings, retrieval=FakeRetrieval(), generate=broken)) as client:
        cid = conversation(client)
        response = client.post(f"/api/v1/conversations/{cid}/stream", json=body())
        assert "event: error" in response.text
        assert "secret-key" not in response.text
        assert not client.get(f"/api/v1/conversations/{cid}").json()["messages"]


def test_reject_untrusted_browser_origin_and_host(client):
    assert (
        client.post(
            "/api/v1/conversations", json={}, headers={"Origin": "https://untrusted.example"}
        ).status_code
        == 403
    )
    assert client.get("/api/v1/cases", headers={"Host": "untrusted.example"}).status_code == 400


def test_sample_ingestion_and_minimum_dimensions(client, settings):
    settings.samples_dir = settings.data_dir / "samples"
    settings.samples_dir.mkdir()
    for eye in ("left", "right"):
        Image.new("RGB", (32, 32)).save(settings.samples_dir / f"123_{eye}.jpg")
    assert client.get("/api/v1/samples").json()["items"] == ["123"]
    response = client.post("/api/v1/samples/123/import")
    assert response.status_code == 201
    assert response.json()["title"] == "本地样例"


def test_concurrent_turns_and_clear_are_rejected(settings):
    import asyncio
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from .conftest import FakeRetrieval

    entered, release = threading.Event(), threading.Event()

    async def generate(messages):
        entered.set()
        await asyncio.to_thread(release.wait, 5)
        return "信息不足，建议眼科评估。[R1] " + DISCLAIMER

    with TestClient(create_app(settings, retrieval=FakeRetrieval(), generate=generate)) as client:
        cid = conversation(client)
        with ThreadPoolExecutor() as pool:
            first = pool.submit(client.post, f"/api/v1/conversations/{cid}/stream", json=body())
            assert entered.wait(3)
            try:
                assert (
                    client.post(
                        f"/api/v1/conversations/{cid}/stream", json=body(request_id="second")
                    ).status_code
                    == 409
                )
                assert client.delete(f"/api/v1/conversations/{cid}/messages").status_code == 409
            finally:
                release.set()
            assert "event: done" in first.result(timeout=5).text


def test_cloud_timeout_does_not_save_partial_answer(settings):
    import asyncio

    from .conftest import FakeRetrieval

    settings.consult_timeout_seconds = 0.02

    async def generate(messages):
        await asyncio.sleep(10)
        return "partial"

    with TestClient(create_app(settings, retrieval=FakeRetrieval(), generate=generate)) as client:
        cid = conversation(client)
        response = client.post(f"/api/v1/conversations/{cid}/stream", json=body())
        assert "event: error" in response.text
        assert "event: done" not in response.text
        assert not client.get(f"/api/v1/conversations/{cid}").json()["messages"]


def test_uploaded_patient_exif_is_removed(client):
    source = io.BytesIO()
    image = Image.new("RGB", (20, 20))
    exif = image.getexif()
    exif[270] = "synthetic patient metadata"
    image.save(source, format="JPEG", exif=exif)
    response = client.post(
        "/api/v1/cases",
        files={
            "left": ("left.jpg", source.getvalue(), "image/jpeg"),
            "right": ("right.jpg", source.getvalue(), "image/jpeg"),
        },
    )
    assert response.status_code == 201
    normalized = client.get(response.json()["images"]["left"]).content
    with Image.open(io.BytesIO(normalized)) as stored:
        assert not stored.getexif()
