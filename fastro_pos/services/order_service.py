from __future__ import annotations

from datetime import datetime
from typing import Callable, Sequence

from ..errors import NotFoundError, ValidationError
from ..jalali import normalize_date, parse_jalali_date_str, to_jalali
from ..models.order import CartItem, Order
from ..repositories.order_repository import NewOrderItem, OrderRepository
from ..repositories.product_repository import ProductRepository
from ..utils.clock import now_iso
from ..utils.formatting import parse_int


class OrderService:
    """Order placement rules.

    Critical guarantees implemented here:
    - the cart must be non-empty with positive integer quantities;
    - price/name/availability are read from the database at placement time
      (the UI never dictates amounts) and frozen into the order items,
      so later price changes or product edits/deletions never touch
      historical invoices;
    - numbering is allocated transactionally by the repository (0000 per
      Jalali day, strictly sequential, duplicate-proof).
    """

    def __init__(
        self,
        orders: OrderRepository,
        products: ProductRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._orders = orders
        self._products = products
        self._clock = clock

    # -- placement ------------------------------------------------------------

    def place_order(self, cart: Sequence[CartItem]) -> Order:
        if not cart:
            raise ValidationError("فاکتور خالی است؛ ابتدا محصول را انتخاب کنید.")

        quantities: dict[int, int] = {}
        for entry in cart:
            if entry.quantity <= 0:
                raise ValidationError("تعداد هر محصول باید حداقل ۱ باشد.")
            quantities[entry.product_id] = quantities.get(entry.product_id, 0) + int(entry.quantity)

        items: list[NewOrderItem] = []
        for product_id, quantity in quantities.items():
            try:
                product = self._products.get(product_id)
            except NotFoundError as exc:
                raise ValidationError("محصولی از فاکتور دیگر وجود ندارد؛ فاکتور را بازبینی کنید.") from exc
            if product.is_deleted or not product.is_active:
                raise ValidationError(f"محصول «{product.name}» در دسترس نیست.")
            items.append(
                NewOrderItem(
                    product_id=product.id,
                    name=product.name,
                    unit_price=product.price,
                    quantity=quantity,
                )
            )

        now = self._clock() if self._clock is not None else datetime.now()
        jy, jm, jd = to_jalali(now.year, now.month, now.day)
        return self._orders.create_order(
            jalali_date=normalize_date(jy, jm, jd),
            created_at=now_iso(now),
            items=items,
        )

    # -- queries ------------------------------------------------------------------

    def get_order(self, order_id: int) -> Order:
        return self._orders.get(order_id)

    def search_orders(
        self,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        daily_number: str | None = None,
    ) -> list[Order]:
        """Normalize UI filters; invalid input raises a Persian ValidationError."""
        parsed_from = self._normalize_filter(date_from, "از تاریخ")
        parsed_to = self._normalize_filter(date_to, "تا تاریخ")
        number: int | None = None
        if daily_number not in (None, ""):
            number = parse_int(daily_number)
            if number is None or number < 0:
                raise ValidationError("شماره سفارش باید یک عدد باشد.")
        return self._orders.search(
            date_from=parsed_from, date_to=parsed_to, daily_number=number
        )

    def today_jalali(self) -> str:
        now = self._clock() if self._clock is not None else datetime.now()
        jy, jm, jd = to_jalali(now.year, now.month, now.day)
        return normalize_date(jy, jm, jd)

    # -- commands ----------------------------------------------------------------

    def void_order(self, order_id: int) -> Order:
        return self._orders.void(order_id)

    @staticmethod
    def _normalize_filter(value: str | None, label: str) -> str | None:
        if value in (None, ""):
            return None
        parsed = parse_jalali_date_str(value)
        if parsed is None:
            raise ValidationError(f"{label} نامعتبر است (مثال صحیح: ۱۴۰۴/۱۰/۲۹).")
        return parsed
