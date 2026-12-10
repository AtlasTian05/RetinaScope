import json

from sqlalchemy import select

from backend.app.db import Feedback, make_database
from scripts.manage import import_feedback


def test_dry_run_mixed_formats_idempotence(settings, tmp_path):
    source = tmp_path / "old"
    source.mkdir()
    row = {
        "probs": [0.1] * 8,
        "preds": [0, 1, 0, 0, 0, 0, 0, 0],
        "correct": False,
        "comment": "旧记录",
    }
    (source / "new.jsonl").write_text(json.dumps(row) + "\nbroken\n")
    (source / "old.json").write_text(
        json.dumps({"probabilities": row["probs"], "predictions": row["preds"], "correct": True})
    )
    result = import_feedback(settings, source)
    assert result["unique"] == 2 and len(result["invalid"]) == 1
    assert not settings.data_dir.exists()
    assert import_feedback(settings, source, True)["inserted"] == 2
    assert import_feedback(settings, source, True)["inserted"] == 0
    engine, sessions = make_database(settings)
    with sessions() as session:
        rows = session.scalars(select(Feedback)).all()
        assert all(r.analysis_id is None and r.result["legacy"] for r in rows)
    engine.dispose()


def test_bad_record_does_not_skip_later_items(settings, tmp_path):
    source = tmp_path / "mixed.json"
    valid = {"probs": [0.1] * 8, "preds": [1, 0, 0, 0, 0, 0, 0, 0], "correct": True}
    source.write_text(json.dumps([{"invalid": True}, valid]))
    result = import_feedback(settings, source)
    assert result["unique"] == 1 and len(result["invalid"]) == 1
