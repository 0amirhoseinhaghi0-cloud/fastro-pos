"""Sales reports page: daily / monthly / per-product, valid orders only."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..errors import FastroError
from ..jalali import normalize_date, today_jalali
from ..utils.formatting import format_count, format_jalali_date_str, format_money
from .widgets import set_table_placeholder, show_error


def _stat_card(title: str) -> tuple[QFrame, QLabel]:
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 10, 14, 10)
    caption = QLabel(title)
    caption.setObjectName("muted")
    value = QLabel("—")
    value.setObjectName("StatValue")
    layout.addWidget(caption)
    layout.addWidget(value)
    return frame, value


class ReportsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self._context = context

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)
        self._tabs.addTab(self._build_daily(), "گزارش روزانه")
        self._tabs.addTab(self._build_monthly(), "گزارش ماهانه")
        self._tabs.addTab(self._build_products(), "فروش محصولات")

    # -- daily -------------------------------------------------------------------------

    def _build_daily(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        row = QHBoxLayout()
        self._daily_date = QLineEdit(format_jalali_date_str(normalize_date(*today_jalali())))
        self._daily_date.setPlaceholderText("تاریخ (مثال: ۱۴۰۴/۱۰/۲۹)")
        row.addWidget(self._daily_date, 1)
        show_btn = QPushButton("نمایش")
        show_btn.setObjectName("Primary")
        show_btn.clicked.connect(self._run_daily)
        row.addWidget(show_btn)
        today_btn = QPushButton("امروز")
        today_btn.clicked.connect(self._daily_today)
        row.addWidget(today_btn)
        layout.addLayout(row)

        grid = QGridLayout()
        self._daily_cards = {}
        for index, title in enumerate(
            (
                "سفارش‌های ثبت‌شده",
                "سفارش‌های معتبر",
                "سفارش‌های باطل‌شده",
                "مجموع فروش (ریال)",
                "محصولات فروخته‌شده",
                "میانگین مبلغ سفارش معتبر (ریال)",
            )
        ):
            frame, value = _stat_card(title)
            self._daily_cards[title] = value
            grid.addWidget(frame, index // 3, index % 3)
        layout.addLayout(grid)
        layout.addStretch(1)
        return page

    def _daily_today(self) -> None:
        self._daily_date.setText(format_jalali_date_str(normalize_date(*today_jalali())))
        self._run_daily()

    def _run_daily(self) -> None:
        try:
            report = self._context.reports.daily_report(self._daily_date.text())
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._daily_cards["سفارش‌های ثبت‌شده"].setText(format_count(report["registered"]))
        self._daily_cards["سفارش‌های معتبر"].setText(format_count(report["valid"]))
        self._daily_cards["سفارش‌های باطل‌شده"].setText(format_count(report["voided"]))
        self._daily_cards["مجموع فروش (ریال)"].setText(format_money(report["total_sales"]))
        self._daily_cards["محصولات فروخته‌شده"].setText(format_count(report["items_sold"]))
        self._daily_cards["میانگین مبلغ سفارش معتبر (ریال)"].setText(format_money(report["average_order"]))

    # -- monthly -------------------------------------------------------------------------

    def _build_monthly(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        row = QHBoxLayout()
        self._year = QComboBox()
        current_year = today_jalali()[0]
        for year in range(current_year - 3, current_year + 2):
            self._year.addItem(format_count(year), year)
        self._year.setCurrentIndex(3)
        self._month = QComboBox()
        month_names = ("فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
                       "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند")
        for index, name in enumerate(month_names, start=1):
            self._month.addItem(name, index)
        self._month.setCurrentIndex(today_jalali()[1] - 1)
        row.addWidget(self._year, 1)
        row.addWidget(self._month, 1)
        show_btn = QPushButton("نمایش")
        show_btn.setObjectName("Primary")
        show_btn.clicked.connect(self._run_monthly)
        row.addWidget(show_btn)
        layout.addLayout(row)

        stats_grid = QGridLayout()
        self._monthly_cards = {}
        # «سفارش‌های معتبر» and «میانگین…» are valid-only; «ثبت‌شده» includes
        # voided ones — titles and values must match (bug fix).
        for index, title in enumerate(
            (
                "مجموع فروش (ریال)",
                "سفارش‌های معتبر",
                "سفارش‌های ثبت‌شده",
                "میانگین مبلغ سفارش معتبر (ریال)",
            )
        ):
            frame, value = _stat_card(title)
            self._monthly_cards[title] = value
            stats_grid.addWidget(frame, index // 2, index % 2)
        layout.addLayout(stats_grid)

        caption = QLabel("پرفروش‌ترین محصولات این ماه:")
        caption.setObjectName("h1")
        layout.addWidget(caption)
        self._top_table = self._make_sales_table()
        layout.addWidget(self._top_table, 1)
        return page

    def _run_monthly(self) -> None:
        try:
            report = self._context.reports.monthly_report(
                int(self._year.currentData()), int(self._month.currentData())
            )
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._monthly_cards["مجموع فروش (ریال)"].setText(format_money(report["total_sales"]))
        self._monthly_cards["سفارش‌های معتبر"].setText(format_count(report["valid"]))
        self._monthly_cards["سفارش‌های ثبت‌شده"].setText(format_count(report["registered"]))
        self._monthly_cards["میانگین مبلغ سفارش معتبر (ریال)"].setText(format_money(report["average_order"]))
        self._fill_sales_table(self._top_table, report["top_products"])

    # -- product sales ------------------------------------------------------------------------

    def _build_products(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        row = QHBoxLayout()
        self._from_date = QLineEdit()
        self._from_date.setPlaceholderText("از تاریخ (مثال: ۱۴۰۴/۱۰/۱)")
        self._to_date = QLineEdit()
        self._to_date.setPlaceholderText("تا تاریخ")
        row.addWidget(self._from_date, 1)
        row.addWidget(self._to_date, 1)
        show_btn = QPushButton("نمایش")
        show_btn.setObjectName("Primary")
        show_btn.clicked.connect(self._run_products)
        row.addWidget(show_btn)
        layout.addLayout(row)

        self._sales_table = self._make_sales_table(with_total=True)
        layout.addWidget(self._sales_table, 1)
        return page

    @staticmethod
    def _make_sales_table(with_total: bool = False) -> QTableWidget:
        table = QTableWidget(0, 3)
        table.setHorizontalHeaderLabels(["نام محصول", "تعداد فروش", "مجموع فروش (ریال)"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        table.setColumnWidth(0, 280)
        table.setColumnWidth(1, 110)
        return table

    @staticmethod
    def _fill_sales_table(table: QTableWidget, rows: list[dict]) -> None:
        if not rows:
            set_table_placeholder(table, "در این بازه فروشی ثبت نشده است")
            return
        table.clearSpans()
        table.setRowCount(0)
        for record in rows:
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(record["name"]))
            table.setItem(row, 1, QTableWidgetItem(format_count(record["qty"])))
            table.setItem(row, 2, QTableWidgetItem(format_money(record["total"])))

    def _run_products(self) -> None:
        try:
            rows = self._context.reports.product_sales(
                self._from_date.text(), self._to_date.text()
            )
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._fill_sales_table(self._sales_table, rows)

    # -- required by main window -------------------------------------------------------------

    def refresh(self) -> None:
        self._run_daily()
        self._run_monthly()
        self._run_products()
