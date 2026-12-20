from __future__ import annotations

from ..errors import CategoryInUseError, ValidationError
from ..models.category import Category
from ..repositories.category_repository import CategoryRepository
from ..repositories.product_repository import ProductRepository


class CategoryService:
    """Category management rules (rename, reorder, safe deletion)."""

    def __init__(self, categories: CategoryRepository, products: ProductRepository) -> None:
        self._categories = categories
        self._products = products

    def list_categories(self) -> list[Category]:
        return self._categories.list_all()

    def create(self, name: str) -> Category:
        return self._categories.create(name)

    def rename(self, category_id: int, name: str) -> None:
        self._categories.rename(category_id, name)

    def set_active(self, category_id: int, active: bool) -> None:
        self._categories.set_active(category_id, active)

    def move(self, category_id: int, direction: int) -> None:
        if direction not in (-1, 1):
            raise ValidationError("جهت جابه‌جایی نامعتبر است.")
        self._categories.move(category_id, direction)

    def delete(self, category_id: int, move_products_to: int | None = None) -> None:
        """Delete a category. If it still has products, ``move_products_to``
        must point at another category — orders are never touched because
        they store their own product snapshots."""
        if move_products_to is not None:
            try:
                self._categories.delete(category_id)
            except CategoryInUseError:
                self._categories.move_products_to(category_id, move_products_to)
                self._categories.delete(category_id)
            return
        self._categories.delete(category_id)
