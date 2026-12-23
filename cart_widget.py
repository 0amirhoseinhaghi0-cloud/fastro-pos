"""Current invoice (cart) panel with the big place-order button."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models.product import Product
from ..utils.formatting import format_count, format_money
from .theme import ACCENT


class CartWidget(QFrame):
    quantity_changed = Signal(int, int)  # product_id, delta
    removed = Signal(int)
    cleared = Signal()
    placed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CartPanel")
        self.setFixedWidth(340)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("فاکتور جاری")
        title.setObjectName("h1")
        header.addWidget(title)
        header.addStretch(1)
        root.addLayout(header)

        self._rows_host = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_host)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._rows_host)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        root.addWidget(scroll, 1)

        self._empty_label = QLabel("برای افزودن، روی محصول کلیک کنید")
        self._empty_label.setObjectName("muted")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._rows_layout.addWidget(self._empty_label)

        self._total = QLabel("مبلغ کل: ۰ ریال")
        self._total.setObjectName("TotalLabel")
        self._total.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._total)

        buttons = QHBoxLayout()
        self._clear_btn = QPushButton("پاک کردن")
        self._clear_btn.setObjectName("Danger")
        self._clear_btn.clicked.connect(self.cleared.emit)
        buttons.addWidget(self._clear_btn)
        self._place_btn = QPushButton("ثبت سفارش و چاپ فاکتور")
        self._place_btn.setObjectName("Primary")
        self._place_btn.setMinimumHeight(58)
        self._place_btn.setEnabled(False)
        self._place_btn.clicked.connect(self.placed.emit)
        buttons.addWidget(self._place_btn, 1)
        root.addLayout(buttons)

    # -- population -----------------------------------------------------------------

    def set_entries(self, entries: list[tuple[Product, int]]) -> None:
        """Rebuild rows (carts are small; clarity beats virtualization)."""
        while self._rows_layout.count() > 1:  # keep the empty-label widget
            item = self._rows_layout.takeAt(self._rows_layout.count() - 1)
            widget = item.widget()
            if widget:
                widget.hide()  # gone immediately; deleteLater frees it later
                widget.deleteLater()
        self._empty_label.setVisible(not entries)

        for product, quantity in entries:
            row = self._build_row(product, quantity)
            self._rows_layout.addWidget(row)

        total = sum(product.price * quantity for product, quantity in entries)
        count = sum(quantity for _, quantity in entries)
        self._total.setText(f"مبلغ کل: {format_money(total)} ریال ({format_count(count)} قلم)")
        # never re-enable the place button while an order is being placed
        self._place_btn.setEnabled(bool(entries) and not self._place_btn.property("busy"))

    def _build_row(self, product: Product, quantity: int) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("QFrame { background: #F7F8FB; border-radius: 10px; }")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        name = QLabel(product.name)
        name.setWordWrap(True)
        name.setMaximumWidth(150)
        layout.addWidget(name, 1)

        info = QVBoxLayout()
        info.setSpacing(2)
        unit = QLabel(f"{format_count(quantity)} × {format_money(product.price)}")
        unit.setStyleSheet(f"color: {ACCENT}; font-size: 9pt;")
        unit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        line_total = QLabel(format_money(product.price * quantity))
        line_total.setStyleSheet("font-weight: bold;")
        line_total.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.addWidget(unit)
        info.addWidget(line_total)
        layout.addLayout(info)

        minus = QPushButton("−")
        minus.setObjectName("StepBtn")
        minus.setFixedWidth(34)
        minus.clicked.connect(lambda _=False, pid=product.id: self.quantity_changed.emit(pid, -1))
        layout.addWidget(minus)
        plus = QPushButton("+")
        plus.setObjectName("StepBtn")
        plus.setFixedWidth(34)
        plus.clicked.connect(lambda _=False, pid=product.id: self.quantity_changed.emit(pid, +1))
        layout.addWidget(plus)
        delete = QPushButton("حذف")
        delete.setObjectName("Danger")
        delete.clicked.connect(lambda _=False, pid=product.id: self.removed.emit(pid))
        layout.addWidget(delete)
        return frame

    # -- busy state (double-click protection) -----------------------------------------

    def set_busy(self, busy: bool) -> None:
        self._place_btn.setProperty("busy", busy)
        self._clear_btn.setEnabled(not busy)
        if busy:
            self._place_btn.setEnabled(False)
        else:
            self._place_btn.setEnabled(bool(self._place_btn.property("has_items")))

    def set_has_items(self, has_items: bool) -> None:
        self._place_btn.setProperty("has_items", has_items)
        if not self._place_btn.property("busy"):
            self._place_btn.setEnabled(has_items)
