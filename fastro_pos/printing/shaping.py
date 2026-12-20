"""Offline Persian text shaping (Arabic presentation forms + bidi).

Receipt text is rendered as an IMAGE, so the printer needs zero Unicode
support. Two engines are supported, selected automatically at import:

1. **Raqm/HarfBuzz (preferred)** — bundled inside Pillow's wheels on
   Windows/macOS/Linux since Pillow 8.2. Highest quality: real OpenType
   shaping with the bundled Vazirmatn font. Raw text is passed straight
   to ``draw.text(..., direction='rtl', language='fa')``.
2. **arabic_reshaper + python-bidi (fallback)** — pure-Python shaping to
   Unicode presentation forms + visual reorder, used only when Raqm is
   unavailable. Both engines are fully offline.
"""
from __future__ import annotations

from PIL import ImageDraw, features
from PIL.ImageFont import FreeTypeFont

import arabic_reshaper
from bidi.algorithm import get_display

_reshaper = arabic_reshaper.ArabicReshaper(
    configuration={
        "delete_harakat": False,
        "support_ligatures": True,
    }
)

# Shaping-control characters are hints for the reshaper but render as stray
# marks in PIL, so they are stripped from the final visual string.
_INVISIBLE = "".join(["\u200b", "\u200c", "\u200d", "\u200e", "\u200f", "\u202a",
                      "\u202b", "\u202c", "\u2066", "\u2067", "\u2068", "\u2069"])

HAS_RAQM = features.check("raqm")


def shape(text: str) -> str:
    """Fallback engine: logical Persian text → printable visual-order glyphs."""
    if not text:
        return ""
    visual = get_display(_reshaper.reshape(text))
    return visual.translate(str.maketrans("", "", _INVISIBLE))


def measure(font: FreeTypeFont, text: str) -> float:
    """Width of ``text`` in pixels under the active engine."""
    if HAS_RAQM:
        return font.getlength(text, direction="rtl", language="fa")
    return font.getlength(shape(text))


def draw_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: FreeTypeFont,
    fill,
    anchor: str,
) -> None:
    """Draw RTL Persian text with the active engine."""
    if HAS_RAQM:
        draw.text(xy, text, font=font, fill=fill, anchor=anchor, direction="rtl", language="fa")
    else:
        draw.text(xy, shape(text), font=font, fill=fill, anchor=anchor)
