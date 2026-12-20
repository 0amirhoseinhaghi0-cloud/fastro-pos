"""String-valued enums persisted in SQLite."""
from __future__ import annotations

from enum import Enum


class OrderStatus(str, Enum):
    VALID = "valid"
    VOID = "void"


class PrintStatus(str, Enum):
    PENDING = "pending"
    PRINTED = "printed"
    FAILED = "failed"
