"""Wall-clock helper, injectable in services for testability."""
from __future__ import annotations

from datetime import datetime


def now_iso(dt: datetime | None = None) -> str:
    """Local timestamp stored with the order: ``YYYY-MM-DD HH:MM:SS``."""
    return (dt or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
