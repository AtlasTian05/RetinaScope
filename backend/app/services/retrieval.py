"""Versioned local embeddings, atomic index manifests, explicit lexical fallback."""

import hashlib
import json
import os
import threading
from uuid import uuid4

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.app.storage import private_directory
from utils import rag as lexical

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
SPLITTER_VERSION = "char700-overlap120-v1"


class RetrievalService:
    def __init__(self, settings, embedding_factory=None, store_factory=None):
        self.settings = settings
        self.root = settings.data_dir / "index"
        self.manifest_path = self.root / "active.json"
        self.lock = threading.RLock()
        self.embedding_factory = embedding_factory
        self.store_factory = store_factory
        self._active = None
        self._store = None
        self._failure = ""

    def documents(self):
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=700, chunk_overlap=120, separators=["\n\n", "\n", "。", " ", ""]
        )
        docs = []
        for file in sorted(self.settings.knowledge_dir.glob("*.md")):
            text = file.read_text(encoding="utf-8")
            digest = hashlib.sha256(text.encode()).hexdigest()
            title = next(
                (line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("#")),
                file.stem,
            )
            for i, chunk in enumerate(splitter.split_text(text)):
                chunk_id = hashlib.sha256(
                    f"{file.name}:{digest}:{i}:{SPLITTER_VERSION}".encode()
                ).hexdigest()
                docs.append(
                    Document(
                        page_content=chunk,
                        metadata={
                            "source": file.name,
                            "title": title,
                            "document_hash": digest,
                            "chunk_id": chunk_id,
                            "provenance": "project_reference_unreviewed",
                        },
                    )
                )
        return docs

    def fingerprint(self):
        files = [
            (p.name, hashlib.sha256(p.read_bytes()).hexdigest())
            for p in sorted(self.settings.knowledge_dir.glob("*.md"))
        ]
        raw = {
            "files": files,
            "model": self.settings.embedding_model,
            "revision": self.settings.embedding_revision,
            "splitter": SPLITTER_VERSION,
        }
        return hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()

    def manifest(self):
        try:
            value = json.loads(self.manifest_path.read_text())
            if not isinstance(value, dict) or not str(value.get("collection", "")).startswith(
                "retina_"
            ):
                return None
            return value
        except (OSError, ValueError):
            return None

    def embeddings(self, allow_download=False):
        if self.embedding_factory:
            return self.embedding_factory(allow_download)
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(
            model_name=self.settings.embedding_model,
            model_kwargs={
                "device": "cpu",
                "revision": self.settings.embedding_revision,
                "local_files_only": not allow_download,
            },
            encode_kwargs={"normalize_embeddings": True},
        )

    def store(self, collection, embeddings, *, create=False):
        if self.store_factory:
            return self.store_factory(collection, embeddings)
        from chromadb.config import Settings
        from langchain_chroma import Chroma

        return Chroma(
            collection_name=collection,
            create_collection_if_not_exists=create,
            embedding_function=embeddings,
            persist_directory=str(self.root / "chroma"),
            client_settings=Settings(anonymized_telemetry=False),
        )

    def integrity(self, manifest):
        if not manifest or manifest.get("fingerprint") != self.fingerprint():
            return False
        try:
            # Do not load embeddings or implicitly create a missing collection.
            store = self.store(manifest["collection"], None)
            expected = manifest.get("chunks", 0)
            return expected > 0 and store._collection.count() == expected
        except Exception:
            return False

    def status(self):
        with self.lock:
            manifest = self.manifest()
            current = self.integrity(manifest)
            return {
                "mode": "vector" if current and not self._failure else "lexical",
                "index_built": bool(manifest),
                "current": current,
                "documents": len(list(self.settings.knowledge_dir.glob("*.md"))),
                "chunks": manifest.get("chunks", 0) if manifest else 0,
                "model": self.settings.embedding_model,
                "reason": self._failure or ("" if current else "向量索引未就绪"),
                "provenance": "project_reference_unreviewed",
            }

    def rebuild(self, allow_download=False):
        with self.lock:
            private_directory(self.settings.data_dir)
            private_directory(self.root)
            fingerprint = self.fingerprint()
            previous = self.manifest()
            if self.integrity(previous):
                return {**self.status(), "unchanged": True}
            docs = self.documents()
            if not docs:
                raise ValueError("知识库为空")
            embeddings = self.embeddings(allow_download)
            name = "retina_" + uuid4().hex
            candidate = self.store(name, embeddings, create=True)
            try:
                candidate.add_documents(docs, ids=[d.metadata["chunk_id"] for d in docs])
                if len(candidate.get()["ids"]) != len(docs):
                    raise RuntimeError("Index verification failed")
                manifest = {
                    "collection": name,
                    "fingerprint": fingerprint,
                    "chunks": len(docs),
                    "model": self.settings.embedding_model,
                    "revision": self.settings.embedding_revision,
                    "splitter": SPLITTER_VERSION,
                }
                self.root.mkdir(parents=True, exist_ok=True)
                temp = self.root / (uuid4().hex + ".tmp")
                temp.write_text(json.dumps(manifest), encoding="utf-8")
                temp.replace(self.manifest_path)
            except Exception:
                candidate.delete_collection()
                raise
            self._active, self._store, self._failure = name, candidate, ""
            # All readers share this lock; no live reader retains the old collection.
            if previous and previous["collection"] != name:
                try:
                    self.store(previous["collection"], embeddings).delete_collection()
                except Exception:
                    pass  # Orphan collection can be removed by offline maintenance.
            return {**self.status(), "unchanged": False}

    def search(self, query: str, limit=4):
        with self.lock:
            manifest = self.manifest()
            if self.integrity(manifest):
                try:
                    if self._active != manifest["collection"]:
                        self._store = self.store(manifest["collection"], self.embeddings(False))
                        self._active = manifest["collection"]
                    matches = self._store.similarity_search_with_relevance_scores(
                        query, k=limit * 2
                    )
                    results, sources = [], set()
                    for doc, score in matches:
                        if score < 0.25 or doc.metadata["source"] in sources:
                            continue
                        sources.add(doc.metadata["source"])
                        results.append(
                            {
                                **doc.metadata,
                                "citation_id": doc.metadata["chunk_id"],
                                "text": doc.page_content,
                                "score": round(float(score), 4),
                                "matched_terms": [],
                            }
                        )
                        if len(results) == limit:
                            break
                    self._failure = ""
                    return self.pack(query, results, "vector")
                except Exception:
                    self._failure = "向量检索不可用，已切换关键词检索"
            lexical._load_chunks.cache_clear()  # Observe corpus edits in fallback too.
            results = lexical.retrieve(query, limit, knowledge_dir=self.settings.knowledge_dir)
            for result in results:
                content_hash = hashlib.sha256(result["text"].encode()).hexdigest()[:16]
                result["citation_id"] = f"{result['chunk_id']}:{content_hash}"
                result["provenance"] = "project_reference_unreviewed"
            return self.pack(query, results, "lexical")

    def pack(self, query, results, mode):
        return {
            "query": query,
            "mode": mode,
            "results": [{**item, "reference": f"R{i}"} for i, item in enumerate(results, 1)],
            "reason": self.status()["reason"] if mode == "lexical" else "",
        }
