from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Category:
    """Product category. ``product_count`` is filled by list queries."""

    id: int | None
    name: str
    sort_order: int = 0
    is_active: bool = True
    product_count: int = 0
    created_at: str = ""
    updated_at: str = ""
