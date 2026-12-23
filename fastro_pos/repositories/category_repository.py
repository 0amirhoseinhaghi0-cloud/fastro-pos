from __future__ import annotations

from ..database.connection import Database
from ..errors import CategoryInUseError, NotFoundError, ValidationError
from ..models.category import Category
from ..utils.clock import now_iso

_BOOL_TO_INT = {True: 1, False: 0}


class CategoryRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    # -- mapping -------------------------------------------------------------

    @staticmethod
    def _to_category(row) -> Category:
        return Category(
            id=int(row["id"]),
            name=row["name"],
            sort_order=int(row["sort_order"]),
            is_active=bool(row["is_active"]),
            product_count=int(row["product_count"]) if "product_count" in row.keys() else 0,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # -- queries -------------------------------------------------------------

    def list_all(self) -> list[Category]:
        rows = self._db.query_all(
            """
            SELECT c.*, (
                SELECT COUNT(*) FROM products p
                WHERE p.category_id = c.id AND p.is_deleted = 0
            ) AS product_count
            FROM categories c
            ORDER BY c.sort_order, c.id
            """
        )
        return [self._to_category(r) for r in rows]

    def get(self, category_id: int) -> Category:
        row = self._db.query_one("SELECT * FROM categories WHERE id = ?", (category_id,))
        if row is None:
            raise NotFoundError("دسته‌بندی موردنظر یافت نشد.")
        return self._to_category(row)

    def count_products(self, category_id: int) -> int:
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM products WHERE category_id = ?", (category_id,)
        )
        return int(row["n"]) if row else 0

    # -- commands -------------------------------------------------------------

    def create(self, name: str) -> Category:
        clean = (name or "").strip()
        if not clean:
            raise ValidationError("نام دسته‌بندی نمی‌تواند خالی باشد.")
        ts = now_iso()
        next_sort = self._db.query_one(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 AS nxt FROM categories"
        )["nxt"]
        try:
            cur = self._db.execute(
                "INSERT INTO categories (name, sort_order, created_at, updated_at)"
                " VALUES (?, ?, ?, ?)",
                (clean, int(next_sort), ts, ts),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ValidationError("دسته‌بندی با این نام از قبل وجود دارد.") from exc
            raise
        return self.get(int(cur.lastrowid))

    def rename(self, category_id: int, name: str) -> None:
        clean = (name or "").strip()
        if not clean:
            raise ValidationError("نام دسته‌بندی نمی‌تواند خالی باشد.")
        try:
            self._db.execute(
                "UPDATE categories SET name = ?, updated_at = ? WHERE id = ?",
                (clean, now_iso(), category_id),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ValidationError("دسته‌بندی با این نام از قبل وجود دارد.") from exc
            raise

    def set_active(self, category_id: int, active: bool) -> None:
        self._db.execute(
            "UPDATE categories SET is_active = ?, updated_at = ? WHERE id = ?",
            (_BOOL_TO_INT[active], now_iso(), category_id),
        )

    def reorder(self, ordered_ids: list[int]) -> None:
        """Persist a full display order (id at index i gets sort_order i)."""
        ts = now_iso()
        with self._db.transaction() as cur:
            for position, category_id in enumerate(ordered_ids):
                cur.execute(
                    "UPDATE categories SET sort_order = ?, updated_at = ? WHERE id = ?",
                    (position, ts, category_id),
                )

    def move(self, category_id: int, direction: int) -> None:
        """Move one step up (-1) or down (+1) in display order."""
        cats = self.list_all()
        ids = [c.id for c in cats]
        if category_id not in ids:
            raise NotFoundError("دسته‌بندی موردنظر یافت نشد.")
        index = ids.index(category_id)
        target = index + direction
        if not 0 <= target < len(ids):
            return
        ids[index], ids[target] = ids[target], ids[index]
        self.reorder(ids)

    def delete(self, category_id: int) -> None:
        """Hard delete — only allowed when no product references the category."""
        count = self.count_products(category_id)
        if count > 0:
            raise CategoryInUseError(
                "این دسته‌بندی دارای محصول است و حذف آن امکان‌پذیر نیست؛"
                " ابتدا محصولات را به دسته دیگری منتقل کنید.",
                product_count=count,
            )
        self._db.execute("DELETE FROM categories WHERE id = ?", (category_id,))

    def move_products_to(self, source_id: int, target_id: int) -> int:
        """Move every product of ``source_id`` into ``target_id``; returns count."""
        if source_id == target_id:
            raise ValidationError("دسته مبدأ و مقصد یکسان است.")
        self.get(target_id)  # ensure target exists
        cur = self._db.execute(
            "UPDATE products SET category_id = ?, updated_at = ? WHERE category_id = ?",
            (target_id, now_iso(), source_id),
        )
        return int(cur.rowcount)
