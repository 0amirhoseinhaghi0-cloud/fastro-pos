from __future__ import annotations

from dataclasses import dataclass, field

from ..config import constants as c
from .enums import OrderStatus, PrintStatus


@dataclass(slots=True, frozen=True)
class CartItem:
    """UI → service intent: "add this much of this product"."""

    product_id: int
    quantity: int


@dataclass(slots=True)
class OrderItem:
    """Immutable snapshot row — name/price are frozen at order time."""

    id: int | None
    order_id: int | None
    product_id: int | None
    product_name: str
    unit_price: int
    quantity: int
    line_total: int
    position: int = 0


@dataclass(slots=True)
class Order:
    id: int | None
    daily_number: int
    jalali_date: str
    created_at: str
    total_amount: int
    items_count: int
    status: OrderStatus = OrderStatus.VALID
    print_status: PrintStatus = PrintStatus.PENDING
    print_attempts: int = 0
    last_print_at: str | None = None
    voided_at: str | None = None
    items: list[OrderItem] = field(default_factory=list)

    @property
    def daily_number_str(self) -> str:
        return f"{self.daily_number:0{c.DAILY_NUMBER_WIDTH}d}"

    @property
    def is_void(self) -> bool:
        return self.status is OrderStatus.VOID

    @property
    def display_date(self) -> str:
        return self.jalali_date.replace("-", "/")

    @property
    def display_time(self) -> str:
        return self.created_at.split(" ")[-1][:5] if " " in self.created_at else self.created_at
