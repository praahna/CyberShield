"""Security validation, temporary file lifecycle, and privacy helpers."""

import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from werkzeug.datastructures import FileStorage
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_IMAGE_MIME = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm"}
ALLOWED_AUDIO_MIME = {
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/ogg",
    "audio/webm",
    "video/webm",  # browsers often tag mic recordings as video/webm
}


def normalize_text(text: str) -> str:
    """Normalize Unicode text (including Indic scripts) and collapse whitespace."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    # Remove zero-width characters often used to evade filters
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def validate_text_input(raw_text: object, max_length: int = 10000) -> tuple[str | None, str | None]:
    """Validate text payload and return (clean_text, error_message)."""
    if raw_text is None or not isinstance(raw_text, str):
        return None, "Please enter text to analyze."
    cleaned = normalize_text(raw_text)
    if not cleaned:
        return None, "Input is empty. Please paste a message or text to check."
    if len(cleaned) > max_length:
        return None, f"Input exceeds the maximum allowed length of {max_length} characters."
    return cleaned, None


@contextmanager
def temporary_upload(file_storage: FileStorage, suffix: str) -> Iterator[Path]:
    """Save an uploaded file to a secure temp path and guarantee deletion."""
    tmp_path: Path | None = None
    try:
        fd, name = tempfile.mkstemp(prefix="cybershield_", suffix=suffix)
        os.close(fd)
        tmp_path = Path(name)
        file_storage.save(str(tmp_path))
        yield tmp_path
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def validate_image_upload(
    file_storage: FileStorage | None,
    max_dimension: int = 4096,
) -> tuple[str | None, str | None]:
    """Validate uploaded image extension, MIME type, and actual image integrity."""
    if not file_storage or not file_storage.filename:
        return None, "No image file provided. Please upload a PNG, JPEG, or WebP image."

    ext = Path(file_storage.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Unsupported image format. Allowed formats: PNG, JPEG, WebP."

    mimetype = (file_storage.mimetype or "").lower()
    if mimetype and mimetype not in ALLOWED_IMAGE_MIME and not mimetype.startswith("image/"):
        return None, "Invalid image content type."

    # Verify image bytes using Pillow without exhausting the stream permanently
    pos = file_storage.stream.tell()
    try:
        with Image.open(file_storage.stream) as img:
            width, height = img.size
            if width <= 0 or height <= 0:
                return None, "Invalid image dimensions."
            if width > max_dimension or height > max_dimension:
                return None, f"Image dimensions exceed {max_dimension}x{max_dimension} pixels."
            fmt = (img.format or "").upper()
            if fmt not in {"PNG", "JPEG", "WEBP"}:
                return None, "File content is not a valid PNG, JPEG, or WebP image."
    except (UnidentifiedImageError, OSError, ValueError):
        return None, "Uploaded file is corrupted or not a readable image."
    finally:
        file_storage.stream.seek(pos)

    return ext, None


def validate_audio_upload(file_storage: FileStorage | None) -> tuple[str | None, str | None]:
    """Validate uploaded audio extension and MIME type."""
    if not file_storage or not file_storage.filename:
        return None, "No audio file provided. Please upload MP3, WAV, M4A, OGG, or WebM."

    ext = Path(file_storage.filename).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        return None, "Unsupported audio format. Allowed formats: MP3, WAV, M4A, OGG, WebM."

    mimetype = (file_storage.mimetype or "").lower()
    if mimetype and mimetype not in ALLOWED_AUDIO_MIME and not mimetype.startswith(("audio/", "video/webm")):
        return None, "Invalid audio content type."

    return ext, None


def redact_for_log(value: str) -> str:
    """Never log submitted user content — return only metadata length."""
    return f"<redacted len={len(value)}>"
