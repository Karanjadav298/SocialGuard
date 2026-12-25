import hashlib
import io
from typing import BinaryIO

import imagehash
from PIL import Image, ImageOps, UnidentifiedImageError


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_WIDTH = 4096
MAX_HEIGHT = 4096
MAX_PIXELS = 25_000_000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_MIME_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}


class ImageValidationError(ValueError):
    pass


def _normalize_image(image: Image.Image) -> Image.Image:
    oriented = ImageOps.exif_transpose(image)
    oriented.load()
    if oriented.mode not in ("RGB", "RGBA"):
        oriented = oriented.convert("RGBA")
    elif oriented.mode == "RGB":
        oriented = oriented.convert("RGBA")
    return oriented


def _pixel_digest(image: Image.Image) -> str:
    digest = hashlib.sha256()
    digest.update(f"{image.width}x{image.height}".encode("ascii"))
    digest.update(image.tobytes())
    return digest.hexdigest()


def validate_and_hash(content: bytes, declared_mime: str | None, label: str) -> dict[str, object]:
    if not content:
        raise ImageValidationError(f"{label} is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise ImageValidationError(f"{label} exceeds the 10 MB size limit.")

    mime_format = ALLOWED_MIME_TYPES.get((declared_mime or "").lower())
    if mime_format is None:
        raise ImageValidationError(
            f"{label} has an unsupported file type. Use JPEG, PNG, or WebP."
        )

    try:
        with Image.open(io.BytesIO(content)) as opened:
            opened.verify()
        with Image.open(io.BytesIO(content)) as opened:
            detected_format = opened.format
            width, height = opened.size
            if detected_format not in ALLOWED_FORMATS:
                raise ImageValidationError(
                    f"{label} has an unsupported image format. Use JPEG, PNG, or WebP."
                )
            if mime_format != detected_format:
                raise ImageValidationError(f"{label} content does not match its declared file type.")
            if width > MAX_WIDTH or height > MAX_HEIGHT:
                raise ImageValidationError(
                    f"{label} dimensions exceed {MAX_WIDTH} x {MAX_HEIGHT} pixels."
                )
            if width * height > MAX_PIXELS:
                raise ImageValidationError(f"{label} exceeds the 25 megapixel limit.")

            normalized = _normalize_image(opened)
            normalized.load()
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageValidationError(f"{label} is not a valid or readable image.") from exc

    perceptual_hash = imagehash.phash(normalized, hash_size=8)
    return {
        "pixel_digest": _pixel_digest(normalized),
        "perceptual_hash": perceptual_hash,
    }


def compare_image_data(first: dict[str, object], second: dict[str, object]) -> dict[str, object]:
    first_hash = first["perceptual_hash"]
    second_hash = second["perceptual_hash"]
    distance = int(first_hash - second_hash)

    exact_match = first["pixel_digest"] == second["pixel_digest"]
    if exact_match:
        category = "exact_match"
        classification = "Exact image match"
        explanation = "The normalized image pixels are identical."
        score = 100
    elif distance <= 5:
        category = "near_identical"
        classification = "Near-identical"
        explanation = "The images appear visually near-identical; resizing, compression, or minor edits may account for differences."
        score = round((64 - distance) / 64 * 100)
    elif distance <= 10:
        category = "visually_similar"
        classification = "Visually similar"
        explanation = "The images share substantial visual characteristics, but are not near-identical."
        score = round((64 - distance) / 64 * 100)
    else:
        category = "different"
        classification = "Different"
        explanation = "The images do not show strong perceptual similarity."
        score = round((64 - distance) / 64 * 100)
        score = max(0, score)

    return {
        "similarity_score": score,
        "category": category,
        "classification": classification,
        "hamming_distance": distance,
        "hash_size": 64,
        "exact_match": exact_match,
        "explanation": explanation,
        "identity_caveat": (
            "Image similarity is a visual comparison signal only. "
            "It does not prove that two accounts belong to the same person or that any impersonation occurred."
        ),
    }
