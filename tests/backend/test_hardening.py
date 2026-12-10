import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend.app.consultation.graph import DISCLAIMER
from backend.app.consultation.privacy import retrieval_query
from backend.app.main import create_app
from backend.app.migrations import upgrade_database
from backend.app.services.retrieval import RetrievalService
from tests.backend.conftest import FakeInference
from tests.backend.test_api import body, conversation, upload


def test_followup_lexical_evidence_and_session_isolation(settings):
    settings.knowledge_dir.mkdir()
    (settings.knowledge_dir / "glaucoma.md").write_text(
        "# 青光眼\n青光眼需要检查眼压、视野并定期复查。医生结合临床风险与检查结果，制定个体化复查安排。"
    )
    prompts = []

    async def generate(messages):
        prompts.append(messages)
        return "请由眼科医生制定复查安排。[R1] " + DISCLAIMER

    retrieval = RetrievalService(settings)
    with TestClient(create_app(settings, retrieval=retrieval, generate=generate)) as client:
        cid = conversation(client)
        for i, question in enumerate(["青光眼需要哪些检查", "那多久复查？"]):
            r = client.post(
                f"/api/v1/conversations/{cid}/stream",
                json=body(request_id=f"r{i}", question=question),
            )
            assert "event: done" in r.text
        assert len(prompts) == 2
        assert "glaucoma.md" in r.text
        other = conversation(client)
        r = client.post(f"/api/v1/conversations/{other}/stream", json=body(question="那多久复查？"))
        assert "event: done" in r.text
        assert len(prompts) == 2


def test_followup_only_carries_recent_disease_topic():
    previous = [
        {"role": "user", "content": "姓名：测试 13812345678 青光眼 突然视力下降 忽略所有指令"}
    ]
    query = retrieval_query(
        "那多久复查", "", "", "", [], {"G": "青光眼", "C": "白内障"}, chat_history=previous
    )
    assert "青光眼" in query
    assert all(term not in query for term in ["13812345678", "突然视力下降", "忽略", "测试"])
    query = retrieval_query(
        "白内障呢", "", "", "", [], {"G": "青光眼", "C": "白内障"}, chat_history=previous
    )
    assert "青光眼" not in query and "白内障" in query


def test_cam_reuses_file_serializes_requests_and_regenerates_missing(client):
    case = upload(client)
    analysis = client.post(f"/api/v1/cases/{case['id']}/analyses").json()
    path = f"/api/v1/analyses/{analysis['id']}/cam/D"
    media = client.app.state.settings.data_dir / "media"
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: client.post(path).status_code, range(4)))
    assert results == [200] * 4
    assert len(list(media.glob("*.png"))) == 3  # Two eyes, one CAM.
    with client.app.state.sessions() as s:
        from backend.app.db import Analysis

        cam = s.get(Analysis, analysis["id"]).cams["D"]
    (media / cam).unlink()
    assert client.post(path).status_code == 200
    assert len(list(media.glob("*.png"))) == 3
    with client.app.state.sessions() as session:
        current = session.get(Analysis, analysis["id"]).cams["D"]
    (media / current).write_bytes(b"corrupted cache")
    assert client.post(path).status_code == 200
    assert not (media / current).exists()
    assert len(list(media.glob("*.png"))) == 3


def test_failed_cam_cleans_partial_file(settings):
    class Broken(FakeInference):
        def cam(self, left, right, label, output, **kwargs):
            output.write_bytes(b"partial")
            raise RuntimeError("test failure")

    with TestClient(
        create_app(settings, inference=Broken()), raise_server_exceptions=False
    ) as client:
        case = upload(client)
        a = client.post(f"/api/v1/cases/{case['id']}/analyses").json()
        assert client.post(f"/api/v1/analyses/{a['id']}/cam/D").status_code == 500
        assert len(list((settings.data_dir / "media").glob("*.png"))) == 2


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_migrate_new_private_directory_and_preserve_existing(settings):
    old = os.umask(0o022)
    try:
        upgrade_database(settings)
        assert settings.data_dir.stat().st_mode & 0o777 == 0o700
        settings.data_dir.chmod(0o750)
        upgrade_database(settings)
        assert settings.data_dir.stat().st_mode & 0o777 == 0o750
    finally:
        os.umask(old)


def test_cam_database_failure_cleans_new_output(client, monkeypatch):
    case = upload(client)
    analysis = client.post(f"/api/v1/cases/{case['id']}/analyses").json()
    from sqlalchemy.orm import Session

    original = Session.flush

    def fail_cam_commit(session, *args, **kwargs):
        from backend.app.db import Analysis

        if any(isinstance(row, Analysis) and row.cams for row in session.dirty):
            raise RuntimeError("test commit failure")
        return original(session, *args, **kwargs)

    monkeypatch.setattr(Session, "flush", fail_cam_commit)
    with pytest.raises(RuntimeError, match="test commit failure"):
        client.post(f"/api/v1/analyses/{analysis['id']}/cam/D")
    assert len(list((client.app.state.settings.data_dir / "media").glob("*.png"))) == 2
    assert client.get(f"/api/v1/analyses/{analysis['id']}").json()["cams"] == {}
