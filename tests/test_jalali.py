"""Jalali calendar correctness (anchored + exhaustive round-trip)."""
from __future__ import annotations

from datetime import date

from fastro_pos.jalali import (
    is_leap_jalali,
    is_valid_jalali,
    jalali_month_length,
    normalize_date,
    parse_jalali_date_str,
    to_gregorian,
    to_jalali,
)

# verified Nowruz anchors
G2J_ANCHORS = [
    ((2020, 3, 20), (1399, 1, 1)),
    ((2021, 3, 21), (1400, 1, 1)),
    ((2022, 3, 21), (1401, 1, 1)),
    ((2023, 3, 21), (1402, 1, 1)),
    ((2024, 3, 20), (1403, 1, 1)),
    ((2025, 3, 21), (1404, 1, 1)),
    ((2026, 3, 21), (1405, 1, 1)),
    ((1970, 1, 1), (1348, 10, 11)),
]


def test_gregorian_to_jalali_anchors():
    for gregorian, jalali in G2J_ANCHORS:
        assert to_jalali(*gregorian) == jalali


def test_jalali_to_gregorian_anchors():
    assert to_gregorian(1403, 12, 30) == (2025, 3, 20)
    assert to_gregorian(1404, 1, 1) == (2025, 3, 21)
    assert to_gregorian(1348, 10, 11) == (1970, 1, 1)


def test_round_trip_every_day_1996_2033():
    current = date(1996, 1, 1)
    end = date(2033, 12, 31)
    step = __import__("datetime").timedelta(days=1)
    while current <= end:
        jy, jm, jd = to_jalali(current.year, current.month, current.day)
        assert to_gregorian(jy, jm, jd) == (current.year, current.month, current.day)
        current += step


def test_leap_years_and_month_lengths():
    assert is_leap_jalali(1403)
    assert not is_leap_jalali(1404)
    assert jalali_month_length(1403, 12) == 30
    assert jalali_month_length(1404, 12) == 29
    assert sum(jalali_month_length(1403, m) for m in range(1, 13)) == 366
    assert sum(jalali_month_length(1404, m) for m in range(1, 13)) == 365
    for jm in range(1, 7):
        assert jalali_month_length(1404, jm) == 31
    for jm in range(7, 12):
        assert jalali_month_length(1404, jm) == 30


def test_validity():
    assert is_valid_jalali(1403, 12, 30)
    assert not is_valid_jalali(1404, 12, 30)
    assert not is_valid_jalali(1404, 13, 1)
    assert not is_valid_jalali(1404, 0, 1)
    assert is_valid_jalali(1404, 6, 31)


def test_parse_and_normalize():
    assert parse_jalali_date_str("1404/10/29") == "1404-10-29"
    assert parse_jalali_date_str("1404-1-5") == "1404-01-05"
    assert parse_jalali_date_str("۱۴۰۴/۱۰/۲۹") == "1404-10-29"
    assert parse_jalali_date_str("1404/13/01") is None
    assert parse_jalali_date_str("1404/12/30") is None  # 1404 is not leap
    assert parse_jalali_date_str("abc") is None
    assert normalize_date(1404, 3, 8) == "1404-03-08"
