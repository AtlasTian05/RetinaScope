from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import Settings  # noqa: E402
from backend.app.services.inference import InferenceService  # noqa: E402


def main():
    parser = argparse.ArgumentParser(
        description="Trusted checkpoint smoke test; uses API-identical preprocessing."
    )
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--right", type=Path, required=True)
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--model-file")
    parser.add_argument("--tta-eval-file")
    parser.add_argument("--no-tta", action="store_true")
    parser.add_argument("--skip-cam", action="store_true", help="Prediction-only baseline check")
    args = parser.parse_args()
    settings = Settings()
    if args.models_dir:
        settings.models_dir = args.models_dir
    if args.model_file:
        settings.model_file = args.model_file
    if args.tta_eval_file:
        settings.tta_eval_file = args.tta_eval_file
    if args.no_tta:
        settings.tta = False
    settings.device = args.device
    service = InferenceService(settings)
    prediction = service.predict(args.left, args.right)
    top_index = max(range(8), key=prediction["probs"].__getitem__)
    label = prediction["labels"][top_index]
    cam_ok = False
    with TemporaryDirectory() as temp:
        output = Path(temp) / "cam.png"
        if not args.skip_cam:
            service.cam(
                args.left, args.right, label, output, expected_version=prediction["model_version"]
            )
            if not output.is_file():
                raise RuntimeError("CAM not generated")
            cam_ok = True
    print(json.dumps({**prediction, "top_label": label, "cam_ok": cam_ok}, ensure_ascii=False))


if __name__ == "__main__":
    main()
