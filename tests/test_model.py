import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from utils.model import LABELS, _apply_thresholds, _normalise_device, get_model_fingerprint


class ModelUtilityTests(unittest.TestCase):
    def test_thresholds_enforce_normal_exclusivity(self):
        thresholds = np.full(len(LABELS), 0.5, dtype=np.float32)
        abnormal = _apply_thresholds(np.array([0.9, 0.8, 0, 0, 0, 0, 0, 0]), thresholds)
        self.assertEqual(abnormal[0], 0)
        self.assertEqual(abnormal[1], 1)
        normal = _apply_thresholds(np.zeros(len(LABELS), dtype=np.float32), thresholds)
        self.assertEqual(normal[0], 1)
        self.assertEqual(normal[1:].sum(), 0)

    def test_model_fingerprint_changes_with_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = root / "best_swin_tiny_linear_asl_cb.pth"
            evaluation = root / "eval_swin_tiny_cb_asl_tta.json"
            model.write_bytes(b"model-v1")
            evaluation.write_text("{}", encoding="utf-8")
            first = get_model_fingerprint(root)
            model.write_bytes(b"model-v2-longer")
            second = get_model_fingerprint(root)
            self.assertNotEqual(first, second)

    def test_requested_cuda_does_not_silently_fall_back(self):
        with patch("utils.model.torch.cuda.is_available", return_value=False):
            with self.assertRaises(RuntimeError):
                _normalise_device("cuda")


if __name__ == "__main__":
    unittest.main()


class InvalidScoreTests(unittest.TestCase):
    def test_nan_thresholds_and_scores_are_rejected(self):
        with self.assertRaises(ValueError):
            _apply_thresholds(np.full(8, np.nan), np.full(8, 0.5))
        with self.assertRaises(ValueError):
            _apply_thresholds(np.full(8, 0.5), np.full(8, np.nan))


class ArtifactValidationTests(unittest.TestCase):
    def test_digest_is_path_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            from utils.model import _file_fingerprint

            a, b = Path(directory) / "a.pth", Path(directory) / "b.pth"
            a.write_bytes(b"identical")
            b.write_bytes(b"identical")
            self.assertEqual(_file_fingerprint(a), _file_fingerprint(b))

    def test_corrupt_calibration_is_not_silently_ignored(self):
        from utils.model import _load_threshold_override

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "eval_swin_tiny_cb_asl_tta.json").write_text("{}")
            with self.assertRaises(ValueError):
                _load_threshold_override(directory, "test-corrupt")

    def test_wrong_input_checkpoint_rejected(self):
        from utils.model import _load_multilabel_model

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "best_swin_tiny_linear_asl_cb.pth").write_bytes(b"test-only")
            with patch(
                "utils.model.load_experiment_checkpoint",
                return_value=(None, np.full(8, 0.5), {"config": {"input_mode": "binocular"}}),
            ):
                with self.assertRaises(ValueError):
                    _load_multilabel_model(directory, "cpu", "test-binocular")


class CheckpointSafetyTests(unittest.TestCase):
    def test_safe_loading_and_label_order_before_construction(self):
        from utils.binocular_label_graph import load_experiment_checkpoint

        with patch(
            "utils.binocular_label_graph.torch.load",
            return_value={"labels": list(reversed(LABELS))},
        ) as load:
            with patch("utils.binocular_label_graph.build_model") as build:
                with self.assertRaisesRegex(ValueError, "label order"):
                    load_experiment_checkpoint("checkpoint.pth")
                load.assert_called_once_with(
                    "checkpoint.pth", map_location="cpu", weights_only=True
                )
                build.assert_not_called()


class BaselineDefaultTests(unittest.TestCase):
    def test_default_configuration_is_swin_cb_asl_baseline(self):
        from backend.app.config import ROOT, Settings

        settings = Settings(_env_file=None)
        self.assertEqual(settings.models_dir, ROOT / "artifacts/models/baselines/swin_tiny_cb_asl")
        self.assertEqual(settings.model_file, "best_swin_tiny_linear_asl_cb.pth")
        self.assertEqual(settings.tta_eval_file, "eval_swin_tiny_cb_asl_tta.json")
        self.assertTrue(settings.tta)

    def test_missing_baseline_does_not_fall_back_to_other_weights(self):
        from utils.model import MODEL_FILENAME, _resolve_model_path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "best_swin_unrelated_asl.pth").write_bytes(b"not-the-selected-baseline")
            self.assertEqual(_resolve_model_path(root), root / MODEL_FILENAME)
            self.assertFalse(_resolve_model_path(root).exists())
