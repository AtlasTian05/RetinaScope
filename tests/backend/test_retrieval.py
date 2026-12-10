import hashlib
import math

import pytest
from langchain_core.embeddings import Embeddings

from backend.app.services.retrieval import RetrievalService


class DeterministicEmbeddings(Embeddings):
    """Synthetic vectors for offline integration, never used in application code."""

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        values = [0.0] * 32
        for char in text:
            values[int(hashlib.sha256(char.encode()).hexdigest()[:4], 16) % 32] += 1
        norm = math.sqrt(sum(v * v for v in values)) or 1
        return [v / norm for v in values]


def service(settings):
    settings.knowledge_dir.mkdir()
    (settings.knowledge_dir / "glaucoma.md").write_text(
        "# 青光眼\n\n青光眼检查包括眼压、视野以及视神经检查。由医生结合临床评估。" * 10
    )
    return RetrievalService(settings, embedding_factory=lambda _: DeterministicEmbeddings())


def test_real_chroma_rebuild_no_download_and_source_cleanup(settings):
    retrieval = service(settings)
    assert retrieval.status()["mode"] == "lexical"
    first = retrieval.rebuild()
    assert first["mode"] == "vector"
    assert retrieval.rebuild()["unchanged"]
    old = retrieval.manifest()["collection"]
    result = retrieval.search("青光眼眼压视野检查")
    assert result["mode"] == "vector" and result["results"]
    assert result["results"][0]["source"] == "glaucoma.md"
    (settings.knowledge_dir / "glaucoma.md").unlink()
    (settings.knowledge_dir / "diabetes.md").write_text(
        "# 糖尿病\n\n糖尿病眼底评估需要眼科医生检查。" * 10
    )
    assert not retrieval.status()["current"]
    retrieval.rebuild()
    assert retrieval.manifest()["collection"] != old
    assert all(r["source"] != "glaucoma.md" for r in retrieval.search("糖尿病眼底")["results"])
    # Verify removed documents are gone even from physical previous collection.
    collections = retrieval._store._client.list_collections()
    assert old not in [getattr(c, "name", c) for c in collections]


def test_failed_build_preserves_previous_manifest(settings):
    retrieval = service(settings)
    retrieval.rebuild()
    before = retrieval.manifest()
    (settings.knowledge_dir / "glaucoma.md").write_text("changed content " * 100)
    retrieval.embedding_factory = lambda _: (_ for _ in ()).throw(OSError("offline"))
    with pytest.raises(OSError):
        retrieval.rebuild()
    assert retrieval.manifest() == before
    assert retrieval.search("眼科")["mode"] == "lexical"


def test_empty_evidence_and_explicit_fallback(settings):
    retrieval = service(settings)
    result = retrieval.search("xzqv129999")
    assert result["mode"] == "lexical" and not result["results"]
    assert result["reason"]
    result = retrieval.search("青光眼")
    assert result["results"][0]["reference"] == "R1"
    old = result["results"][0]["citation_id"]
    (settings.knowledge_dir / "glaucoma.md").write_text(
        "# 青光眼\n\n青光眼需要测量眼压和医生评估。修改后的材料。" * 10
    )
    assert retrieval.search("青光眼")["results"][0]["citation_id"] != old


@pytest.mark.parametrize("damage", ["missing", "empty"])
def test_damaged_active_collection_is_detected_and_rebuilt(settings, damage):
    retrieval = service(settings)
    retrieval.rebuild()
    previous = retrieval.manifest()
    if damage == "missing":
        retrieval._store.delete_collection()
    else:
        retrieval._store.delete(ids=retrieval._store.get()["ids"])
    # A fresh process must not trust just a valid corpus fingerprint.
    restarted = RetrievalService(settings, embedding_factory=lambda _: DeterministicEmbeddings())
    assert not restarted.status()["current"]
    assert restarted.search("青光眼")["mode"] == "lexical"
    result = restarted.rebuild()
    assert result["mode"] == "vector" and not result["unchanged"]
    assert restarted.manifest()["collection"] != previous["collection"]
    assert restarted.search("青光眼")["results"]


def test_failed_candidate_verification_preserves_previous_index(settings, monkeypatch):
    retrieval = service(settings)
    retrieval.rebuild()
    before = retrieval.manifest()
    original = retrieval.store
    (settings.knowledge_dir / "glaucoma.md").write_text("# 青光眼\n变化后的检查说明。" * 20)

    def store(collection, embeddings, *, create=False):
        candidate = original(collection, embeddings, create=create)
        if create:
            monkeypatch.setattr(candidate, "get", lambda: {"ids": []})
        return candidate

    monkeypatch.setattr(retrieval, "store", store)
    with pytest.raises(RuntimeError, match="verification"):
        retrieval.rebuild()
    assert retrieval.manifest() == before
    collections = retrieval._store._client.list_collections()
    assert [getattr(c, "name", c) for c in collections] == [before["collection"]]
