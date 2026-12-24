from __future__ import annotations

import logging

from ..errors import FastroError
from ..models.enums import PrintStatus
from ..models.order import Order
from ..printing.escpos_encoder import image_to_escpos_bytes
from ..printing.printer_connection import create_connection
from ..printing.receipt_data import ReceiptData, ReceiptItem
from ..printing.receipt_renderer import ReceiptRenderer
from ..jalali import normalize_date, today_jalali
from ..repositories.order_repository import OrderRepository
from ..services.settings_service import SettingsService
from ..utils.formatting import format_jalali_date_str, to_persian_digits

log = logging.getLogger(__name__)


class PrintService:
    """Print orchestration: build → render → encode → send → record result.

    The order is ALWAYS persisted first (service is only called after a
    successful save); a print failure only updates ``print_status`` and
    never deletes or re-registers the order.
    """

    def __init__(
        self,
        orders: OrderRepository,
        settings: SettingsService,
        fonts_dir,
    ) -> None:
        self._orders = orders
        self._settings = settings
        self._fonts_dir = fonts_dir

    # -- receipt assembly ---------------------------------------------------------

    def build_receipt_data(self, order: Order) -> ReceiptData:
        items = [
            ReceiptItem(
                name=i.product_name,
                quantity=i.quantity,
                unit_price=i.unit_price,
                line_total=i.line_total,
            )
            for i in order.items
        ]
        return ReceiptData(
            restaurant_name=self._settings.restaurant_name(),
            order_number=to_persian_digits(order.daily_number_str),
            date_display=format_jalali_date_str(order.jalali_date),
            time_display=to_persian_digits(order.display_time),
            items=items,
            items_count=order.items_count,
            total_amount=order.total_amount,
            phone=to_persian_digits(self._settings.contact_phone()),
            address=self._settings.contact_address(),
            footer_message=self._settings.receipt_footer(),
            font_scale=self._settings.receipt_font_scale(),
            font_family=self._settings.receipt_font(),
        )

    def _render_payload(self, data: ReceiptData) -> bytes:
        renderer = ReceiptRenderer(self._fonts_dir, data.font_scale, data.font_family)
        image = renderer.render(data)
        return image_to_escpos_bytes(image)

    # -- commands -------------------------------------------------------------------

    def print_order(self, order_id: int, *, reprint: bool = False) -> PrintStatus:
        order = self._orders.get(order_id)
        payload = self._render_payload(self.build_receipt_data(order))
        error: FastroError | None = None
        try:
            connection = create_connection(self._settings.printer_name())
            connection.send(payload)
        except FastroError as exc:
            error = exc
        self._orders.set_print_result(order_id, ok=error is None)
        log.info(
            "PRINT order=%s reprint=%s result=%s",
            order.daily_number_str, reprint, "ok" if error is None else error,
        )
        if error is not None:
            raise error
        return PrintStatus.PRINTED

    def print_test(self, printer_name: str) -> None:
        """Print a test page through the settings page (no order involved)."""
        today = normalize_date(*today_jalali())
        data = ReceiptData(
            restaurant_name=self._settings.restaurant_name(),
            order_number="----",
            date_display=format_jalali_date_str(today),
            time_display="----",
            items=[ReceiptItem(name="تست چاپ — اتصال سالم", quantity=1, unit_price=0, line_total=0)],
            items_count=1,
            total_amount=0,
            phone=to_persian_digits(self._settings.contact_phone()),
            address=self._settings.contact_address(),
            footer_message="اگر این برگه کامل چاپ شد، چاپگر آماده کار است.",
            font_scale=self._settings.receipt_font_scale(),
            font_family=self._settings.receipt_font(),
        )
        payload = self._render_payload(data)
        create_connection(printer_name).send(payload)
        log.info("TEST PRINT sent to %s", printer_name)
