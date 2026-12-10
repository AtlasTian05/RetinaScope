"""v1-compatible binocular preprocessing and image quality checks."""

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageStat

PREPROCESSING_VERSION = "binocular-rgb-brightness1.2-512-v1"


def merge_eye_images(
    left_img: Image.Image, right_img: Image.Image, enhance: bool = True
) -> Image.Image:
    """Merge left and right eye images into one side-by-side RGB image."""
    left_img = left_img.convert("RGB")
    right_img = right_img.convert("RGB")
    if enhance:
        left_img = ImageEnhance.Brightness(left_img).enhance(1.2)
        right_img = ImageEnhance.Brightness(right_img).enhance(1.2)

    def crop_black_border(image: Image.Image) -> Image.Image:
        bg = Image.new(image.mode, image.size, (0, 0, 0))
        bbox = ImageChops.difference(image, bg).getbbox()
        return image.crop(bbox) if bbox else image

    if left_img.size != right_img.size:
        left_img = crop_black_border(left_img)
        right_img = crop_black_border(right_img).resize(left_img.size)

    merged_img = Image.new(
        "RGB", (left_img.width + right_img.width, max(left_img.height, right_img.height))
    )
    merged_img.paste(left_img, (0, 0))
    merged_img.paste(right_img, (left_img.width, 0))
    return merged_img


def assess_image_quality(image: Image.Image):
    rgb = image.convert("RGB")
    gray = rgb.convert("L")
    stat = ImageStat.Stat(gray)
    brightness = float(stat.mean[0])
    contrast = float(stat.stddev[0])
    width, height = rgb.size

    border = max(4, min(width, height) // 40)
    border_mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(border_mask)
    draw.rectangle([0, 0, width, border], fill=255)
    draw.rectangle([0, height - border, width, height], fill=255)
    draw.rectangle([0, 0, border, height], fill=255)
    draw.rectangle([width - border, 0, width, height], fill=255)
    border_pixels = np.array(gray)[np.array(border_mask) == 255]
    dark_border_ratio = float((border_pixels < 12).mean()) if border_pixels.size else 0.0

    checks = [
        {
            "name": "亮度",
            "status": "fail" if brightness < 35 else "warn" if brightness < 55 else "ok",
            "value": f"{brightness:.0f}/255",
            "note": "图像过暗"
            if brightness < 35
            else "略暗，建议复核"
            if brightness < 55
            else "可接受",
        },
        {
            "name": "对比度",
            "status": "warn" if contrast < 28 else "ok",
            "value": f"{contrast:.0f}",
            "note": "对比度偏低，可能影响病灶观察" if contrast < 28 else "可接受",
        },
        {
            "name": "分辨率",
            "status": "warn" if min(width, height) < 512 else "ok",
            "value": f"{width} x {height}",
            "note": "低于模型目标尺寸" if min(width, height) < 512 else "可接受",
        },
        {
            "name": "黑边",
            "status": "warn" if dark_border_ratio > 0.65 else "ok",
            "value": f"{dark_border_ratio:.0%}",
            "note": "检测到较大黑边" if dark_border_ratio > 0.65 else "可接受",
        },
    ]
    overall = (
        "fail"
        if any(item["status"] == "fail" for item in checks)
        else "warn"
        if any(item["status"] == "warn" for item in checks)
        else "ok"
    )
    return {"overall": overall, "checks": checks}
