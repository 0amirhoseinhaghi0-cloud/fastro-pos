from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Product:
    """A menu product. ``price`` is integer Rial; ``image_path`` is a file
    name relative to the product-images directory (portable across machines).
    Deletion is always soft (``is_deleted``) so old orders stay intact."""

    id: int | None
    name: str
    price: int
    category_id: int
    image_path: str | None = None
    is_active: bool = True
    is_deleted: bool = False
    sort_order: int = 0
    created_at: str = ""
    updated_at: str = ""
