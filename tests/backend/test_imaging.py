import threading
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image

from backend.app.imaging import assess_image_quality, merge_eye_images
from backend.app.services.inference import InferenceService


def test_rgb_order_brightness_and_conditional_resize():
    left = Image.new("RGB", (10, 12), (100, 0, 0))
    right = Image.new("RGB", (10, 12), (0, 100, 0))
    output = merge_eye_images(left, right)
    assert output.size == (20, 12)
    assert output.getpixel((0, 0)) == (120, 0, 0)
    assert output.getpixel((10, 0)) == (0, 120, 0)
    assert merge_eye_images(left, right.resize((8, 8))).size == (20, 12)
    assert merge_eye_images(left.convert("L"), right).mode == "RGB"
    assert assess_image_quality(Image.new("RGB", (100, 100)))["overall"] == "fail"


def test_inference_and_cam_share_lock(settings, tmp_path):
    service = InferenceService(settings)
    active, maximum = 0, 0
    lock = threading.Lock()

    class Module:
        LABELS = ["N"]

        def operation(self):
            nonlocal active, maximum
            with lock:
                active += 1
                maximum = max(maximum, active)
            time.sleep(0.02)
            with lock:
                active -= 1

        def predict_scores(self, *args):
            self.operation()
            return SimpleNamespace(
                probs=np.array([1.0]),
                preds=np.array([1]),
                thresholds=np.array([0.5]),
                model_version="test",
                device="cpu",
                tta_enabled=False,
                inference_ms=1,
            )

        def generate_cam(self, *args):
            self.operation()
            return SimpleNamespace(image=Image.new("RGB", (10, 10)), generation_ms=1)

    service.module = lambda: Module()
    left, right = tmp_path / "left.png", tmp_path / "right.png"
    Image.new("RGB", (10, 10)).save(left)
    Image.new("RGB", (10, 10)).save(right)
    threads = [
        threading.Thread(target=service.predict, args=(left, right)),
        threading.Thread(target=service.cam, args=(left, right, "N", tmp_path / "cam.png")),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert maximum == 1


def test_cam_refuses_model_changed_since_analysis(settings, tmp_path):
    import pytest

    from backend.app.services.inference import InferenceUnavailable

    service = InferenceService(settings)
    service.module = lambda: SimpleNamespace(get_model_fingerprint=lambda _: "new-version")
    with pytest.raises(InferenceUnavailable):
        service.cam(
            tmp_path / "left.png",
            tmp_path / "right.png",
            "D",
            tmp_path / "cam.png",
            expected_version="old-version",
        )
