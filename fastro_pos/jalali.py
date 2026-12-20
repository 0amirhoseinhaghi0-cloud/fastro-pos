"""Solar Hijri (Jalali) calendar conversions — pure Python, fully offline.

Algorithm ported from the well-known ``jalaali-js`` implementation
(Behrang Noruzi Niya, MIT license) which uses truncated integer division.
``_div`` / ``_mod`` below intentionally reproduce *truncation* semantics
(like C / JavaScript ``~~``), NOT Python floor semantics, because the
algorithm relies on them for negative intermediate values.

Storage format used across the app: zero-padded ``YYYY-MM-DD`` Jalali text
(so lexicographic comparison == chronological comparison) and display
format ``YYYY/MM/DD`` converted to Persian digits in the UI layer.
"""
from __future__ import annotations

from datetime import date, datetime

__all__ = [
    "to_jalali",
    "to_gregorian",
    "is_leap_jalali",
    "jalali_month_length",
    "is_valid_jalali",
    "today_jalali",
    "normalize_date",
    "parse_jalali_date_str",
]

_MIN_YEAR = 1200
_MAX_YEAR = 1600

# --- truncated integer division (matches jalaali-js semantics) --------------


def _div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _mod(a: int, b: int) -> int:
    return a - _div(a, b) * b


# --- core algorithm ----------------------------------------------------------

_BREAKS = [
    -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
    1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178,
]


def _jal_cal(jy: int) -> dict:
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    jump = 0
    for i in range(1, len(_BREAKS)):
        jm = _BREAKS[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return {"leap": leap, "gy": gy, "march": march}


def _g2d(gy: int, gm: int, gd: int) -> int:
    d = (
        _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4)
        + _div(153 * _mod(gm + 9, 12) + 2, 5)
        + gd
        - 34840408
    )
    return d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752


def _d2g(jdn: int) -> tuple[int, int, int]:
    j = 4 * jdn + 139361631
    j = j + _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def _j2d(jy: int, jm: int, jd: int) -> int:
    r = _jal_cal(jy)
    return _g2d(r["gy"], 3, r["march"]) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1


def _d2j(jdn: int) -> tuple[int, int, int]:
    gy = _d2g(jdn)[0]
    jy = gy - 621
    r = _jal_cal(jy)
    jdn1f = _g2d(gy, 3, r["march"])
    k = jdn - jdn1f
    if k >= 0:
        if k <= 185:
            return jy, _div(k, 31) + 1, _mod(k, 31) + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if r["leap"] == 1:
            k += 1
    return jy, 7 + _div(k, 30), _mod(k, 30) + 1


# --- public API ---------------------------------------------------------------


def to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """Convert a Gregorian date to (jy, jm, jd)."""
    return _d2j(_g2d(gy, gm, gd))


def to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """Convert a Jalali date to (gy, gm, gd)."""
    return _d2g(_j2d(jy, jm, jd))


def is_leap_jalali(jy: int) -> bool:
    return _jal_cal(jy)["leap"] == 0


def jalali_month_length(jy: int, jm: int) -> int:
    if not 1 <= jm <= 12:
        raise ValueError("month must be 1..12")
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if is_leap_jalali(jy) else 29


def is_valid_jalali(jy: int, jm: int, jd: int) -> bool:
    if not _MIN_YEAR <= jy <= _MAX_YEAR:
        return False
    if not 1 <= jm <= 12:
        return False
    return 1 <= jd <= jalali_month_length(jy, jm)


def today_jalali(now: datetime | None = None) -> tuple[int, int, int]:
    """Current local date as (jy, jm, jd). ``now`` is injectable for tests."""
    dt = now or datetime.now()
    return to_jalali(dt.year, dt.month, dt.day)


def normalize_date(jy: int, jm: int, jd: int) -> str:
    """Zero-padded, sortable storage format: ``YYYY-MM-DD`` (Jalali)."""
    return f"{jy:04d}-{jm:02d}-{jd:02d}"


def parse_jalali_date_str(text: str) -> str | None:
    """Parse ``1404/10/29`` or ``1404-10-29`` (Persian or Latin digits).

    Returns the normalized ``YYYY-MM-DD`` string, or ``None`` when the
    input is not a valid Jalali date.
    """
    cleaned = (text or "").strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    cleaned = cleaned.replace("/", "-").replace(".", "-")
    parts = [p for p in cleaned.split("-") if p != ""]
    if len(parts) != 3:
        return None
    try:
        jy, jm, jd = (int(p) for p in parts)
    except ValueError:
        return None
    if not is_valid_jalali(jy, jm, jd):
        return None
    return normalize_date(jy, jm, jd)
