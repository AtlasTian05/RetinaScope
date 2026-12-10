#!/usr/bin/env python3
"""Offline application maintenance. Run from repository root: python -m scripts.manage."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from sqlalchemy import select

from backend.app.config import Settings
from backend.app.db import Feedback, make_database
from backend.app.domain import LABELS
from backend.app.migrations import upgrade_database
from backend.app.services.retrieval import RetrievalService


def normalize(record):
    def vector(name, alias):
        value = record.get(name, record.get(alias))
        if isinstance(value, dict):
            value = [value[label] for label in LABELS]
        if not isinstance(value, list) or len(value) != 8:
            raise ValueError(f"{name}: expected 8 values")
        return [float(v) for v in value]

    probs, preds = vector("probs", "probabilities"), vector("preds", "predictions")
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in probs):
        raise ValueError("Invalid probabilities")
    if any(v not in (0, 1) for v in preds):
        raise ValueError("Invalid predictions")
    correct = record.get("correct")
    if not isinstance(correct, bool):
        raise ValueError("Missing boolean reviewer verdict")
    confidence = record.get("confidence")
    if confidence is not None:
        confidence = int(confidence)
        if not 1 <= confidence <= 5:
            confidence = None
    result = {"labels": LABELS, "probs": probs, "preds": [int(v) for v in preds], "legacy": True}
    payload = {
        "correct": correct,
        "flagged": bool(record.get("flag_for_review", record.get("flagged", False))),
        "confidence": confidence,
        "comment": str(record.get("comment", "")),
        "result": result,
    }
    created_at = record.get("created_at", record.get("timestamp"))
    if created_at:
        payload["created_at"] = str(created_at)
    # Stable content identity also distinguishes integer ids reused across files.
    identity = {
        "record_id": record.get("record_id"),
        "id": record.get("id"),
        "patient_id": record.get("patient_id", record.get("img_id")),
        **payload,
    }
    payload["source_key"] = (
        "legacy:"
        + hashlib.sha256(
            json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    )
    return payload


def read_legacy(path):
    files = (
        sorted(p for p in path.rglob("*") if p.is_file() and p.suffix in {".json", ".jsonl"})
        if path.is_dir()
        else [path]
    )
    records, errors = [], []
    for file in files:
        try:
            text = file.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            errors.append({"file": file.name, "error": "unreadable"})
            continue
        lines = text.splitlines() if file.suffix == ".jsonl" else [text]
        for i, text in enumerate(lines, 1):
            if not text.strip():
                continue
            try:
                value = json.loads(text)
                values = (
                    value
                    if isinstance(value, list)
                    else value.get("records", [value])
                    if isinstance(value, dict)
                    else []
                )
                for item in values:
                    try:
                        records.append(normalize(item))
                    except (ValueError, TypeError, KeyError, AttributeError):
                        errors.append({"file": file.name, "line": i, "error": "invalid record"})
            except (ValueError, TypeError, KeyError, AttributeError):
                errors.append({"file": file.name, "line": i, "error": "invalid record"})
    return records, errors


def import_feedback(settings, path, apply=False):
    records, errors = read_legacy(path)
    unique = {r["source_key"]: r for r in records}
    report = {
        "valid": len(records),
        "unique": len(unique),
        "invalid": errors,
        "inserted": 0,
        "dry_run": not apply,
    }
    if not apply:
        return report
    engine, sessions = make_database(settings)
    try:
        upgrade_database(settings)
        with sessions.begin() as session:
            existing = set(session.scalars(select(Feedback.source_key)).all())
            for key, record in unique.items():
                if key not in existing:
                    session.add(Feedback(**record))
                    report["inserted"] += 1
    finally:
        engine.dispose()
    return report


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    index = sub.add_parser("index")
    index.add_argument(
        "--allow-download", action="store_true", help="Explicitly permit embedding model download"
    )
    legacy = sub.add_parser("import-feedback")
    legacy.add_argument("path", type=Path)
    legacy.add_argument("--apply", action="store_true", help="Default is read-only dry-run")
    sub.add_parser("migrate")
    args = parser.parse_args()
    settings = Settings()
    if args.command == "index":
        report = RetrievalService(settings).rebuild(allow_download=args.allow_download)
    elif args.command == "import-feedback":
        report = import_feedback(settings, args.path, args.apply)
    else:
        upgrade_database(settings)
        report = {"migration": "head"}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
