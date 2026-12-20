"""Receipt font loading (bundled Vazirmatn families, SIL OFL 1.1)."""
from __future__ import annotations

from pathlib import Path

from PIL import ImageFont


def load_font(
    fonts_dir: Path, size: int, bold: bool = False, family: str = "Vazirmatn"
) -> ImageFont.FreeTypeFont:
    """Load a bundled font file with graceful fallback to any available TTF."""
    weight = "Bold" if bold else "Regular"
    candidates = [
        fonts_dir / f"{family}-{weight}.ttf",
        fonts_dir / f"Vazirmatn-{weight}.ttf",
        *sorted(fonts_dir.glob("*.ttf")),
    ]
    for candidate in candidates:
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    return ImageFont.load_default()
