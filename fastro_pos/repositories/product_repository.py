from __future__ import annotations

from ..database.connection import Database
from ..errors import NotFoundError, ValidationError
from ..models.product import Product
from ..utils.clock import now_iso

_BOOL_TO_INT = {True: 1, False: 0}
_UPDATABLE = {"name", "price", "category_id", "image_path", "is_active", "sort_order"}


class ProductRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    # -- mapping ---------------------------------------------------------------

    @staticmethod
    def _to_product(row) -> Product:
        return Product(
            id=int(row["id"]),
            name=row["name"],
            price=int(row["price"]),
            category_id=int(row["category_id"]),
            image_path=row["image_path"],
            is_active=bool(row["is_active"]),
            is_deleted=bool(row["is_deleted"]),
            sort_order=int(row["sort_order"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # -- queries ----------------------------------------------------------------

    def list_products(
        self,
        *,
        category_id: int | None = None,
        include_deleted: bool = False,
        search: str | None = None,
        sort: str = "default",
    ) -> list[Product]:
        joins = ""
        where: list[str] = []
        params: list = []
        if not include_deleted:
            where.append("p.is_deleted = 0")
        if category_id is not None:
            where.append("p.category_id = ?")
            params.append(category_id)
        if search:
            where.append("p.name LIKE ?")
            params.append(f"%{search.strip()}%")

        order_by = {
            "default": "p.sort_order, p.id",
            "name": "p.name",
            "price_asc": "p.price",
            "price_desc": "p.price DESC",
            "best_selling": "sold DESC, p.sort_order, p.id",
        }.get(sort, "p.sort_order, p.id")

        if sort == "best_selling":
            joins = (
                " LEFT JOIN (SELECT oi.product_id AS pid, SUM(oi.quantity) AS sold"
                " FROM order_items oi JOIN orders o ON o.id = oi.order_id"
                " WHERE o.status = 'valid' GROUP BY oi.product_id) s ON s.pid = p.id"
            )

        sql = f"SELECT p.* FROM products p{joins}"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY {order_by}"
        return [self._to_product(r) for r in self._db.query_all(sql, params)]

    def get(self, product_id: int) -> Product:
        row = self._db.query_one("SELECT * FROM products WHERE id = ?", (product_id,))
        if row is None:
            raise NotFoundError("محصول موردنظر یافت نشد.")
        return self._to_product(row)

    def count_by_category(self, category_id: int) -> int:
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM products WHERE category_id = ? AND is_deleted = 0",
            (category_id,),
        )
        return int(row["n"]) if row else 0

    # -- commands ------------------------------------------------------------------

    def create(
        self,
        *,
        name: str,
        price: int,
        category_id: int,
        image_path: str | None = None,
        is_active: bool = True,
    ) -> Product:
        clean = (name or "").strip()
        if not clean:
            raise ValidationError("نام محصول نمی‌تواند خالی باشد.")
        price = int(price)
        if price < 0:
            raise ValidationError("قیمت نمی‌تواند منفی باشد.")
        ts = now_iso()
        next_sort = self._db.query_one(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 AS nxt FROM products WHERE category_id = ?",
            (category_id,),
        )["nxt"]
        try:
            cur = self._db.execute(
                "INSERT INTO products (name, price, category_id, image_path, is_active,"
                " sort_order, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (clean, price, category_id, image_path, _BOOL_TO_INT[is_active], int(next_sort), ts, ts),
            )
        except Exception as exc:
            if "FOREIGN KEY" in str(exc):
                raise ValidationError("دسته‌بندی انتخاب‌شده معتبر نیست.") from exc
            raise
        return self.get(int(cur.lastrowid))

    def update_fields(self, product_id: int, fields: dict) -> Product:
        unknown = set(fields) - _UPDATABLE
        if unknown:
            raise ValidationError("فیلد نامعتبر برای به‌روزرسانی محصول.")
        assignments = ", ".join(f"{key} = ?" for key in fields)
        params = list(fields.values())
        self._db.execute(
            f"UPDATE products SET {assignments}, updated_at = ? WHERE id = ?",
            (*params, now_iso(), product_id),
        )
        return self.get(product_id)

    def soft_delete(self, product_id: int) -> None:
        self._db.execute(
            "UPDATE products SET is_deleted = 1, is_active = 0, updated_at = ? WHERE id = ?",
            (now_iso(), product_id),
        )

    def restore(self, product_id: int) -> None:
        self._db.execute(
            "UPDATE products SET is_deleted = 0, is_active = 1, updated_at = ? WHERE id = ?",
            (now_iso(), product_id),
        )

    def set_active(self, product_id: int, active: bool) -> None:
        self._db.execute(
            "UPDATE products SET is_active = ?, updated_at = ? WHERE id = ?",
            (_BOOL_TO_INT[active], now_iso(), product_id),
        )

    def move(self, product_id: int, direction: int) -> None:
        """Swap display order with a neighbour inside the same category."""
        product = self.get(product_id)
        siblings = self.list_products(category_id=product.category_id)
        ids = [p.id for p in siblings]
        index = ids.index(product_id)
        target = index + direction
        if not 0 <= target < len(ids):
            return
        ids[index], ids[target] = ids[target], ids[index]
        self.reorder(ids)

    def reorder(self, ordered_ids: list[int]) -> None:
        ts = now_iso()
        with self._db.transaction() as cur:
            for position, product_id in enumerate(ordered_ids):
                cur.execute(
                    "UPDATE products SET sort_order = ?, updated_at = ? WHERE id = ?",
                    (position, ts, product_id),
                )
