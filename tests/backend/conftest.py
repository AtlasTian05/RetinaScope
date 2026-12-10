import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.config import Settings
from backend.app.consultation.graph import DISCLAIMER
from backend.app.domain import LABELS
from backend.app.main import create_app


class FakeInference:
    def __init__(self):
        self.calls = 0

    def available(self):
        return True

    def predict(self, left, right):
        self.calls += 1
        return {
            "labels": LABELS,
            "probs": [0.1, 0.8, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            "preds": [0, 1, 0, 0, 0, 0, 0, 0],
            "thresholds": [0.5] * 8,
            "model_version": "test-only",
            "device": "cpu",
            "tta_enabled": True,
            "inference_ms": 1,
            "preprocessing_version": "test",
            "scope": "merged_binocular",
        }

    def cam(self, left, right, label, output, **kwargs):
        Image.new("RGB", (20, 20), "red").save(output)


class FakeRetrieval:
    def __init__(self):
        self.calls = []

    def status(self):
        return {
            "mode": "lexical",
            "documents": 8,
            "index_built": False,
            "current": False,
            "reason": "test-only",
        }

    def search(self, query, limit=4):
        self.calls.append(query)
        return {
            "mode": "lexical",
            "results": [
                {
                    "reference": "R1",
                    "citation_id": "test-hash",
                    "source": "glaucoma.md",
                    "title": "青光眼",
                    "text": "相关检查须由眼科医生评估。",
                    "score": 1,
                }
            ],
        }

    def rebuild(self, allow_download=False):
        return {"unchanged": False}


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "private",
        models_dir=tmp_path / "models",
        knowledge_dir=tmp_path / "knowledge",
        samples_dir=tmp_path / "no-samples",
        api_key="",
        deepseek_api_key="",
        allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        allowed_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    )


@pytest.fixture
def client(settings):
    inference, retrieval = FakeInference(), FakeRetrieval()

    async def generate(messages):
        return "当前信息不足，建议眼科检查评估。[R1]\n\n" + DISCLAIMER

    app = create_app(settings, inference=inference, retrieval=retrieval, generate=generate)
    with TestClient(app) as client:
        yield client
