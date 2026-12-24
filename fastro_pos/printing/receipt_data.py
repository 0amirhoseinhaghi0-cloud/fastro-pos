from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True, frozen=True)
class ReceiptItem:
    """One line of the receipt (snapshot values, already computed)."""

    name: str
    quantity: int
    unit_price: int
    line_total: int


@dataclass(slots=True, frozen=True)
class ReceiptData:
    """Everything the renderer needs — pre-formatted display strings."""

    restaurant_name: str
    order_number: str  # zero-padded daily number, e.g. 0012
    date_display: str  # e.g. ۱۴۰۴/۱۰/۲۹
    time_display: str  # e.g. ۱۴:۳۰
    items: list[ReceiptItem] = field(default_factory=list)
    items_count: int = 0
    total_amount: int = 0
    phone: str = ""  # contact phone printed under the totals (optional)
    address: str = ""  # contact address printed under the phone (optional)
    footer_message: str = ""
    font_scale: str = "normal"
    font_family: str = "Vazirmatn"
