"""Trusted, local inference. One lock covers forward passes and CAM hooks."""

import importlib
import os
import pickle
import threading
from pathlib import Path

from PIL import Image

from backend.app.imaging import PREPROCESSING_VERSION, merge_eye_images


class InferenceUnavailable(RuntimeError):
    pass


class InferenceService:
    def __init__(self, settings):
        self.settings = settings
        self.lock = threading.RLock()
        self._module = None

    def available(self):
        return (self.settings.models_dir / self.settings.model_file).is_file()

    def module(self):
        if not self.available():
            raise InferenceUnavailable("模型权重未配置")
        if self._module is None:
            try:
                # Configure BEFORE importing the legacy module; no .env ordering ambiguity.
                os.environ["RETINASCOPE_MODEL_FILE"] = self.settings.model_file
                os.environ["RETINASCOPE_ENABLE_TTA"] = "1" if self.settings.tta else "0"
                os.environ["RETINASCOPE_TTA_EVAL_FILE"] = self.settings.tta_eval_file
                self._module = importlib.import_module("utils.model")
                self._module.MODEL_FILENAME = self.settings.model_file
                self._module.ENABLE_TTA = self.settings.tta
                self._module.TTA_EVAL_FILENAME = self.settings.tta_eval_file
            except ImportError as exc:
                raise InferenceUnavailable("推理依赖未安装") from exc
        return self._module

    @staticmethod
    def merged(left: Path, right: Path):
        with Image.open(left) as a, Image.open(right) as b:
            return merge_eye_images(a, b)

    def predict(self, left: Path, right: Path) -> dict:
        with self.lock:
            module = self.module()
            try:
                result = module.predict_scores(
                    self.merged(left, right), self.settings.models_dir, self.settings.device
                )
            except (OSError, EOFError, pickle.UnpicklingError, KeyError, TypeError) as exc:
                raise InferenceUnavailable("权重文件无效") from exc
            return {
                "labels": module.LABELS,
                "probs": result.probs.tolist(),
                "preds": result.preds.tolist(),
                "thresholds": result.thresholds.tolist(),
                "model_version": result.model_version,
                "device": result.device,
                "tta_enabled": result.tta_enabled,
                "inference_ms": result.inference_ms,
                "preprocessing_version": PREPROCESSING_VERSION,
                "scope": "merged_binocular",
            }

    def cam(
        self, left: Path, right: Path, label: str, output: Path, expected_version: str | None = None
    ):
        with self.lock:
            module = self.module()
            if (
                expected_version
                and module.get_model_fingerprint(self.settings.models_dir) != expected_version
            ):
                raise InferenceUnavailable("模型已更新，需要重新分析")
            try:
                result = module.generate_cam(
                    self.merged(left, right), label, self.settings.models_dir, self.settings.device
                )
            except (
                OSError,
                EOFError,
                pickle.UnpicklingError,
                KeyError,
                TypeError,
                ValueError,
                RuntimeError,
            ) as exc:
                raise InferenceUnavailable("模型与配置不兼容") from exc
            if result.image is None:
                raise InferenceUnavailable("当前模型无法生成热力图")
            result.image.save(output, format="PNG")
            return {"label": label, "generation_ms": result.generation_ms}
