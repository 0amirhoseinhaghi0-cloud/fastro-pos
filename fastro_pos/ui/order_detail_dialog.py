"""Order detail dialog with reprint/void actions."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..errors import FastroError
from ..models.enums import OrderStatus, PrintStatus
from ..utils.formatting import format_count, format_jalali_date_str, format_money, to_persian_digits
from .widgets import ask_confirm, show_error, show_info, show_warning


class OrderDetailDialog(QDialog):
    def __init__(self, context, order_id: int, parent=None) -> None:
        super().__init__(parent)
        self._context = context
        self._order_id = order_id
        self.setWindowTitle("جزئیات سفارش")
        self.setMinimumSize(520, 480)

        self._root = QVBoxLayout(self)
        self._root.setSpacing(10)
        self._order: object = None
        self._load()

    def _load(self) -> None:
        # clear previous content
        while self._root.count():
            item = self._root.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        order = self._context.orders.get_order(self._order_id)
        self._order = order

        header = QFrame()
        header.setObjectName("Card")
        grid = QGridLayout(header)
        grid.setContentsMargins(14, 12, 14, 12)
        rows = (
            ("شماره سفارش:", order.daily_number_str),
            ("تاریخ:", format_jalali_date_str(order.jalali_date)),
            ("ساعت:", to_persian_digits(order.display_time)),
            ("مبلغ کل:", f"{format_money(order.total_amount)} ریال"),
            ("وضعیت:", "باطل‌شده" if order.is_void else "معتبر"),
            ("وضعیت چاپ:", self._print_text(order)),
        )
        for index, (label, value) in enumerate(rows):
            grid.addWidget(QLabel(label), index // 2, (index % 2) * 2)
            value_label = QLabel(value)
            value_label.setStyleSheet("font-weight: bold;")
            grid.addWidget(value_label, index // 2, (index % 2) * 2 + 1)
        self._root.addWidget(header)

        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["نام محصول", "تعداد", "قیمت واحد (ریال)", "جمع (ریال)"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        table.setColumnWidth(0, 240)
        table.setColumnWidth(1, 60)
        table.setColumnWidth(2, 130)
        for item in order.items:
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(item.product_name))
            table.setItem(row, 1, QTableWidgetItem(format_count(item.quantity)))
            table.setItem(row, 2, QTableWidgetItem(format_money(item.unit_price)))
            table.setItem(row, 3, QTableWidgetItem(format_money(item.line_total)))
        self._root.addWidget(table, 1)

        buttons = QHBoxLayout()
        reprint = QPushButton("چاپ مجدد")
        reprint.clicked.connect(self._reprint)
        buttons.addWidget(reprint)
        if order.status is OrderStatus.VALID:
            void_btn = QPushButton("ابطال سفارش")
            void_btn.setObjectName("Danger")
            void_btn.clicked.connect(self._void)
            buttons.addWidget(void_btn)
        buttons.addStretch(1)
        close_btn = QPushButton("بستن")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        self._root.addLayout(buttons)

    @staticmethod
    def _print_text(order) -> str:
        names = {
            PrintStatus.PRINTED: "چاپ‌شده",
            PrintStatus.FAILED: "ناموفق",
            PrintStatus.PENDING: "در انتظار",
        }
        text = names[order.print_status]
        if order.print_attempts:
            text += f" — {format_count(order.print_attempts)} تلاش"
        return text

    def _reprint(self) -> None:
        try:
            self._context.printing.print_order(self._order_id, reprint=True)
            show_info(self, "چاپ مجدد انجام شد.", title="چاپ مجدد")
            self._load()
        except FastroError as exc:
            show_warning(
                self, f"چاپ ناموفق بود:\n{exc}\n\nسفارش حفظ شده است؛ بعداً دوباره تلاش کنید."
            )

    def _void(self) -> None:
        order = self._order
        if not ask_confirm(
            self, "ابطال سفارش",
            f"سفارش {order.daily_number_str} باطل شود؟\nمبلغ آن از گزارش فروش حذف می‌شود، اما رکورد آن حفظ خواهد شد.",
        ):
            return
        try:
            self._context.orders.void_order(self._order_id)
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._load()
