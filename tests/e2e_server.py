"""Disposable browser-test server. Never imported by the production entrypoint."""

import os
from pathlib import Path

from backend.app.config import ROOT, Settings
from backend.app.main import create_app as application


def create_app():
    root = Path(os.environ["RETINASCOPE_E2E_RUN_DIR"]).resolve()
    token = os.environ["RETINASCOPE_E2E_TOKEN"]
    if not root.name.startswith("retinascope-e2e-") or (root / ".owner").read_text() != token:
        raise RuntimeError("An owned disposable test directory is required")
    real_model = os.environ.get("RETINASCOPE_E2E_REAL_MODEL") == "1"
    settings = Settings(
        _env_file=None,
        data_dir=root / "runtime",
        models_dir=(ROOT / "artifacts/models/baselines/swin_tiny_cb_asl")
        if real_model
        else root / "no-models",
        samples_dir=root / "no-samples",
        knowledge_dir=ROOT / "knowledge",
        api_key="",
        deepseek_api_key="",
        allowed_hosts=["127.0.0.1", "localhost"],
        allowed_origins=[os.environ["RETINASCOPE_E2E_WEB"]],
        device="cpu",
    )
    app = application(settings)

    @app.get("/api/v1/__e2e__", include_in_schema=False)
    def identity():
        return {"token": token, "disposable": True, "real_model": real_model}

    return app
