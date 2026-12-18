from __future__ import annotations

import hashlib
import json
import re
import struct
import warnings
from pathlib import Path
from typing import Any


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.replace(":", "-"))
    return slug.strip("-") or "unnamed"


def numeric(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def normalize_number(value: float | None) -> int | float | None:
    if value is None:
        return None
    if value.is_integer():
        return int(value)
    return round(value, 4)


def relative_or_absolute(path: Path, base: Path) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve()))
    except ValueError:
        return str(path.resolve())


def resolve_within(root: Path, value: str | Path, *, label: str = "path") -> Path:
    """Resolve an artifact path while rejecting absolute and symlink escapes."""

    root = root.resolve()
    path = Path(value)
    if path.is_absolute():
        raise ValueError(f"{label} must be relative to {root}: {value}")
    resolved = (root / path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError(f"{label} escapes {root}: {value}") from error
    return resolved


MAX_IMAGE_PIXELS = 25_000_000
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_png_size(path: Path | str) -> tuple[int, int]:
    """Return ``(width, height)`` of a PNG from its IHDR chunk, stdlib only.

    The extract path must not need Pillow just to learn a screenshot's size.
    Pixel guard, mirroring Pillow's decompression-bomb check this replaces:
    more than ``MAX_IMAGE_PIXELS`` warns, more than twice that is refused.
    """

    with open(path, "rb") as handle:
        head = handle.read(24)
    if len(head) < 24 or head[:8] != _PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise ValueError(f"{path}: not a PNG image (no IHDR chunk)")
    width, height = struct.unpack(">II", head[16:24])
    pixels = width * height
    if pixels > 2 * MAX_IMAGE_PIXELS:
        raise ValueError(
            f"{path}: image is {width}x{height} ({pixels} pixels), above the "
            f"{2 * MAX_IMAGE_PIXELS}-pixel limit"
        )
    if pixels > MAX_IMAGE_PIXELS:
        warnings.warn(
            f"{path}: image is {width}x{height} ({pixels} pixels), above "
            f"{MAX_IMAGE_PIXELS}",
            RuntimeWarning,
            stacklevel=2,
        )
    return width, height
