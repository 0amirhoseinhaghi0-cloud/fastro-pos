"""Persian digit and money formatting helpers.

All money is stored and computed as integer Rials; this module only shapes
the presentation (thousand separators + Persian digits).
"""
from __future__ import annotations

from datetime import datetime

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
# Both Persian (U+06F0–06F9) and Arabic (U+0660–0669) digit ranges: some
# Windows Persian IMEs emit the Arabic range, which previously slipped
# through digit parsing in forms.
_EN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def to_persian_digits(text: str) -> str:
    return (text or "").translate(_FA_DIGITS)


def to_latin_digits(text: str) -> str:
    return (text or "").translate(_EN_DIGITS)


def format_money(amount: int) -> str:
    """``250000`` → ``۲۵۰,۰۰۰`` (integer Rial, thousand separator)."""
    return f"{int(amount):,}".translate(_FA_DIGITS)


def format_count(value: int) -> str:
    """Plain integer with Persian digits (no separator)."""
    return to_persian_digits(str(int(value)))


def format_grouped(value: int) -> str:
    return f"{int(value):,}".translate(_FA_DIGITS)


def format_jalali_date(jy: int, jm: int, jd: int) -> str:
    return to_persian_digits(f"{jy:04d}/{jm:02d}/{jd:02d}")


def format_jalali_date_str(normalized: str) -> str:
    """``1404-10-29`` → ``۱۴۰۴/۱۰/۲۹``."""
    return to_persian_digits(normalized.replace("-", "/"))


def format_time(dt: datetime, with_seconds: bool = False) -> str:
    fmt = "%H:%M:%S" if with_seconds else "%H:%M"
    return to_persian_digits(dt.strftime(fmt))


def parse_int(text: str) -> int | None:
    """Parse an integer from mixed Persian/Latin digits; ``None`` if invalid."""
    cleaned = to_latin_digits(text or "").strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None
