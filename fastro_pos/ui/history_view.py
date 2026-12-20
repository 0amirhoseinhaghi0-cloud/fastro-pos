"""Order history: filters, details, reprint, void."""
from __future__ import annotations

from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..errors import FastroError
from ..jalali import normalize_date, today_jalali
from ..models.enums import OrderStatus, PrintStatus
from ..utils.formatting import format_count, format_jalali_date_str, format_money, to_persian_digits
from .order_detail_dialog import OrderDetailDialog
from .theme import DANGER, OK
from .widgets import ask_confirm, set_table_placeholder, show_error, show_info, show_warning

_COLUMNS = ("شماره", "تاریخ", "ساعت", "اقلام", "مبلغ (ریال)", "وضعیت", "چاپ", "عملیات")
_ROLE_ORDER_ID = Qt.ItemDataRole.UserRole


class HistoryPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self._context = context

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        filters = QHBoxLayout()
        self._from_date = QLineEdit()
        self._from_date.setPlaceholderText("از تاریخ (مثال: ۱۴۰۴/۱۰/۲۹)")
        self._to_date = QLineEdit()
        self._to_date.setPlaceholderText("تا تاریخ")
        self._number = QLineEdit()
        self._number.setPlaceholderText("شماره سفارش")
        filters.addWidget(self._from_date, 1)
        filters.addWidget(self._to_date, 1)
        filters.addWidget(self._number, 1)

        today_btn = QPushButton("فقط امروز")
        today_btn.clicked.connect(self._filter_today)
        filters.addWidget(today_btn)
        search_btn = QPushButton("نمایش")
        search_btn.setObjectName("Primary")
        search_btn.clicked.connect(self._reload)
        filters.addWidget(search_btn)
        reset_btn = QPushButton("پاک کردن فیلترها")
        reset_btn.clicked.connect(self._reset_filters)
        filters.addWidget(reset_btn)
        root.addLayout(filters)

        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 90)
        self._table.setColumnWidth(2, 80)
        self._table.setColumnWidth(3, 70)
        self._table.setColumnWidth(4, 140)
        self._table.setColumnWidth(5, 110)
        self._table.setColumnWidth(6, 170)
        self._table.setColumnWidth(7, 300)
        self._table.doubleClicked.connect(lambda *_: self._open_selected_detail())
        root.addWidget(self._table, 1)

    # -- filters -------------------------------------------------------------------

    def refresh(self) -> None:
        self._reload()

    def _reset_filters(self) -> None:
        self._from_date.clear()
        self._to_date.clear()
        self._number.clear()
        self._reload()

    def _filter_today(self) -> None:
        today = format_jalali_date_str(normalize_date(*today_jalali()))
        self._from_date.setText(today)
        self._to_date.setText(today)
        self._reload()

    # -- table ----------------------------------------------------------------------

    def _reload(self) -> None:
        try:
            orders = self._context.orders.search_orders(
                date_from=self._from_date.text(),
                date_to=self._to_date.text(),
                daily_number=self._number.text(),
            )
        except FastroError as exc:
            show_error(self, str(exc))
            return

        has_filters = bool(
            self._from_date.text().strip()
            or self._to_date.text().strip()
            or self._number.text().strip()
        )
        if not orders:
            set_table_placeholder(
                self._table,
                "سفارشی مطابق فیلترها یافت نشد" if has_filters else "هنوز سفارشی ثبت نشده است",
            )
            return

        self._table.setRowCount(len(orders))
        print_map = {
            PrintStatus.PRINTED: "چاپ‌شده",
            PrintStatus.FAILED: "ناموفق",
            PrintStatus.PENDING: "در انتظار",
        }
        for row, order in enumerate(orders):
            number_item = QTableWidgetItem(order.daily_number_str)
            number_item.setData(_ROLE_ORDER_ID, order.id)
            if order.is_void:
                number_item.setForeground(Qt.GlobalColor.red)
            self._table.setItem(row, 0, number_item)
            self._table.setItem(row, 1, QTableWidgetItem(format_jalali_date_str(order.jalali_date)))
            self._table.setItem(row, 2, QTableWidgetItem(to_persian_digits(order.display_time)))
            self._table.setItem(row, 3, QTableWidgetItem(format_count(order.items_count)))
            self._table.setItem(row, 4, QTableWidgetItem(format_money(order.total_amount)))

            status_item = QTableWidgetItem("باطل‌شده" if order.is_void else "معتبر")
            status_color = QColor(DANGER if order.is_void else OK)
            status_item.setForeground(QBrush(status_color))
            font = status_item.font()
            font.setBold(True)
            status_item.setFont(font)
            self._table.setItem(row, 5, status_item)

            print_text = print_map[order.print_status]
            if order.print_attempts > 1:
                print_text += f" ({format_count(order.print_attempts)} تلاش)"
            self._table.setItem(row, 6, QTableWidgetItem(print_text))

            actions = QWidget()
            layout = QHBoxLayout(actions)
            layout.setContentsMargins(4, 2, 4, 2)
            layout.setSpacing(6)
            detail_btn = QPushButton("جزئیات")
            detail_btn.clicked.connect(partial(self._open_detail_for, order.id))
            layout.addWidget(detail_btn)
            reprint_btn = QPushButton("چاپ مجدد")
            reprint_btn.clicked.connect(partial(self._reprint, order.id))
            layout.addWidget(reprint_btn)
            if order.status is OrderStatus.VALID:
                void_btn = QPushButton("ابطال")
                void_btn.setObjectName("Danger")
                void_btn.clicked.connect(partial(self._void, order.id, order.daily_number_str))
                layout.addWidget(void_btn)
            layout.addStretch(1)
            self._table.setCellWidget(row, 7, actions)
            self._table.setRowHeight(row, 48)

    # -- actions ------------------------------------------------------------------------

    def _selected_order_id(self) -> int | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        return int(item.data(_ROLE_ORDER_ID)) if item else None

    def _open_selected_detail(self) -> None:
        order_id = self._selected_order_id()
        if order_id is not None:
            self._open_detail_for(order_id)

    def _open_detail_for(self, order_id: int) -> None:
        dialog = OrderDetailDialog(self._context, order_id, parent=self)
        dialog.exec()
        self._reload()

    def _reprint(self, order_id: int) -> None:
        try:
            self._context.printing.print_order(order_id, reprint=True)
            show_info(self, "چاپ مجدد انجام شد.", title="چاپ مجدد")
        except FastroError as exc:
            show_warning(
                self,
                f"چاپ ناموفق بود:\n{exc}\n\nسفارش در سوابق باقی مانده است؛ بعداً دوباره تلاش کنید.",
                title="چاپ مجدد",
            )
        self._reload()

    def _void(self, order_id: int, number_str: str) -> None:
        if not ask_confirm(
            self, "ابطال سفارش",
            f"سفارش {number_str} باطل شود؟\nمبلغ آن از گزارش فروش حذف می‌شود، اما رکورد آن برای پیگیری حفظ خواهد شد.",
        ):
            return
        try:
            self._context.orders.void_order(order_id)
        except FastroError as exc:
            show_error(self, str(exc))
        self._reload()
