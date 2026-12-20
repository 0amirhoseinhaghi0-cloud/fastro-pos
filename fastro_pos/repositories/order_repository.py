"""Order persistence — including the atomic daily-number allocator.

The daily order number is allocated inside the SAME ``BEGIN IMMEDIATE``
transaction that inserts the order and its items, so:
- numbers are gapless 0,1,2,... per Jalali day (starting at 0000),
- a new Jalali day starts again at 0000 (new counter row),
- the clock being set back to a past date resumes that date's counter —
  the UNIQUE(jalali_date, daily_number) constraint makes duplicates
  impossible in any scenario.
"""
from __future__ import annotations

from typing import NamedTuple, Sequence

from ..database.connection import Database
from ..errors import NotFoundError, ValidationError
from ..models.enums import OrderStatus, PrintStatus
from ..models.order import Order, OrderItem
from ..utils.clock import now_iso


class NewOrderItem(NamedTuple):
    product_id: int | None
    name: str
    unit_price: int
    quantity: int


class OrderRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    # -- mapping ---------------------------------------------------------------

    @staticmethod
    def _to_order(row) -> Order:
        return Order(
            id=int(row["id"]),
            daily_number=int(row["daily_number"]),
            jalali_date=row["jalali_date"],
            created_at=row["created_at"],
            total_amount=int(row["total_amount"]),
            items_count=int(row["items_count"]),
            status=OrderStatus(row["status"]),
            print_status=PrintStatus(row["print_status"]),
            print_attempts=int(row["print_attempts"]),
            last_print_at=row["last_print_at"],
            voided_at=row["voided_at"],
        )

    @staticmethod
    def _to_item(row) -> OrderItem:
        return OrderItem(
            id=int(row["id"]),
            order_id=int(row["order_id"]),
            product_id=row["product_id"],
            product_name=row["product_name"],
            unit_price=int(row["unit_price"]),
            quantity=int(row["quantity"]),
            line_total=int(row["line_total"]),
            position=int(row["position"]),
        )

    def _items_for(self, order_id: int) -> list[OrderItem]:
        rows = self._db.query_all(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY position, id",
            (order_id,),
        )
        return [self._to_item(r) for r in rows]

    # -- commands ----------------------------------------------------------------

    def create_order(
        self, *, jalali_date: str, created_at: str, items: Sequence[NewOrderItem]
    ) -> Order:
        if not items:
            raise ValidationError("فاکتور خالی است؛ ثبت سفارش بدون محصول امکان‌پذیر نیست.")
        computed: list[NewOrderItem] = []
        total = 0
        count = 0
        for item in items:
            name = (item.name or "").strip()
            if not name:
                raise ValidationError("نام محصول در فاکتور خالی است.")
            if item.quantity <= 0:
                raise ValidationError("تعداد هر محصول باید حداقل ۱ باشد.")
            if item.unit_price < 0:
                raise ValidationError("قیمت واحد نمی‌تواند منفی باشد.")
            computed.append(NewOrderItem(item.product_id, name, item.unit_price, item.quantity))
            total += item.unit_price * item.quantity
            count += item.quantity

        with self._db.transaction() as cur:
            cur.execute(
                "SELECT last_number FROM daily_counters WHERE jalali_date = ?",
                (jalali_date,),
            )
            row = cur.fetchone()
            if row is None:
                number = 0
                cur.execute(
                    "INSERT INTO daily_counters (jalali_date, last_number) VALUES (?, ?)",
                    (jalali_date, number),
                )
            else:
                number = int(row["last_number"]) + 1
                cur.execute(
                    "UPDATE daily_counters SET last_number = ? WHERE jalali_date = ?",
                    (number, jalali_date),
                )
            cur.execute(
                "INSERT INTO orders (daily_number, jalali_date, created_at,"
                " total_amount, items_count) VALUES (?, ?, ?, ?, ?)",
                (number, jalali_date, created_at, total, count),
            )
            order_id = int(cur.lastrowid)
            for position, item in enumerate(computed):
                cur.execute(
                    "INSERT INTO order_items (order_id, product_id, product_name,"
                    " unit_price, quantity, line_total, position) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        order_id,
                        item.product_id,
                        item.name,
                        item.unit_price,
                        item.quantity,
                        item.unit_price * item.quantity,
                        position,
                    ),
                )
        return self.get(order_id)

    def set_print_result(self, order_id: int, ok: bool, when: str | None = None) -> None:
        status = PrintStatus.PRINTED if ok else PrintStatus.FAILED
        self._db.execute(
            "UPDATE orders SET print_status = ?, print_attempts = print_attempts + 1,"
            " last_print_at = ? WHERE id = ?",
            (status.value, when or now_iso(), order_id),
        )

    def void(self, order_id: int, when: str | None = None) -> Order:
        """Void an order (idempotent). The record is never deleted."""
        order = self.get(order_id)
        if order.is_void:
            return order
        self._db.execute(
            "UPDATE orders SET status = 'void', voided_at = ? WHERE id = ?",
            (when or now_iso(), order_id),
        )
        return self.get(order_id)

    # -- queries -------------------------------------------------------------------

    def get(self, order_id: int) -> Order:
        row = self._db.query_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if row is None:
            raise NotFoundError("سفارش موردنظر یافت نشد.")
        order = self._to_order(row)
        order.items = self._items_for(order_id)
        return order

    def search(
        self,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        daily_number: int | None = None,
        limit: int = 1000,
    ) -> list[Order]:
        where: list[str] = []
        params: list = []
        if date_from:
            where.append("jalali_date >= ?")
            params.append(date_from)
        if date_to:
            where.append("jalali_date <= ?")
            params.append(date_to)
        if daily_number is not None:
            where.append("daily_number = ?")
            params.append(daily_number)
        sql = "SELECT * FROM orders"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY jalali_date DESC, daily_number DESC LIMIT ?"
        params.append(int(limit))
        orders = [self._to_order(r) for r in self._db.query_all(sql, params)]
        for order in orders:
            order.items = self._items_for(int(order.id))
        return orders
