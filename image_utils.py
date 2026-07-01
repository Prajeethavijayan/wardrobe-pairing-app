from __future__ import annotations

from io import BytesIO
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener
except ImportError:  # pragma: no cover - handled by the app at upload time.
    register_heif_opener = None
else:
    register_heif_opener()


HEIC_EXTENSIONS = {".heic", ".heif"}


def save_upload(uploaded_file, upload_dir: Path) -> Path:
    upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(uploaded_file.name).suffix.lower() or ".jpg"
    if suffix in HEIC_EXTENSIONS:
        if register_heif_opener is None:
            raise RuntimeError("HEIC support is missing. Install pillow-heif and restart the app.")
        target = upload_dir / f"{uuid4().hex}.jpg"
        image = Image.open(BytesIO(uploaded_file.getvalue()))
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.save(target, format="JPEG", quality=92)
    else:
        target = upload_dir / f"{uuid4().hex}{suffix}"
        target.write_bytes(uploaded_file.getbuffer())
    return target


def dominant_rgb(image_path: Path) -> tuple[int, int, int]:
    image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    image.thumbnail((180, 180))
    pixels = np.asarray(image).reshape(-1, 3)

    # Ignore near-white backgrounds and deep shadows so clothes drive the result.
    brightness = pixels.mean(axis=1)
    mask = (brightness > 35) & (brightness < 245)
    filtered = pixels[mask] if mask.any() else pixels

    quantized = (filtered // 24) * 24
    colors, counts = np.unique(quantized, axis=0, return_counts=True)
    dominant = colors[counts.argmax()] + 12
    return tuple(int(value) for value in dominant)
