"""Product management page (table with full CRUD + ordering)."""
from __future__ import annotations

from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..errors import FastroError
from ..utils.formatting import format_money
from .product_dialog import ProductDialog
from .widgets import ask_confirm, set_table_placeholder, show_error, show_info

_COLUMNS = ("تصویر", "نام محصول", "دسته‌بندی", "قیمت (ریال)", "وضعیت", "عملیات")


class ProductsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self._context = context

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        toolbar = QHBoxLayout()
        add_btn = QPushButton("افزودن محصول")
        add_btn.setObjectName("Primary")
        add_btn.clicked.connect(self._add_product)
        toolbar.addWidget(add_btn)

        self._category_filter = QComboBox()
        self._category_filter.addItem("همه دسته‌ها", None)
        toolbar.addWidget(self._category_filter)

        self._show_deleted = QCheckBox("نمایش حذف‌شده‌ها")
        self._show_deleted.toggled.connect(self._reload)
        toolbar.addWidget(self._show_deleted)
        toolbar.addStretch(1)

        self._up_btn = QPushButton("انتقال به بالا")
        self._up_btn.clicked.connect(lambda: self._move(-1))
        self._down_btn = QPushButton("انتقال به پایین")
        self._down_btn.clicked.connect(lambda: self._move(+1))
        toolbar.addWidget(self._up_btn)
        toolbar.addWidget(self._down_btn)
        root.addLayout(toolbar)

        self._table = QTableWidget(0, len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setWordWrap(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self._table.setColumnWidth(0, 70)
        self._table.setColumnWidth(2, 140)
        self._table.setColumnWidth(3, 130)
        self._table.setColumnWidth(4, 110)
        self._table.setColumnWidth(5, 240)
        self._table.cellDoubleClicked.connect(lambda *_: self._edit_selected())
        self._category_filter.currentIndexChanged.connect(lambda _i: self._reload())
        root.addWidget(self._table, 1)

    # -- refresh ------------------------------------------------------------------

    def refresh(self) -> None:
        selected = self._category_filter.currentData()
        self._category_filter.blockSignals(True)
        self._category_filter.clear()
        self._category_filter.addItem("همه دسته‌ها", None)
        for category in self._context.categories.list_categories():
            self._category_filter.addItem(category.name, category.id)
        if selected is not None:
            index = self._category_filter.findData(selected)
            self._category_filter.setCurrentIndex(max(0, index))
        self._category_filter.blockSignals(False)
        self._reload()

    def _reload(self) -> None:
        category_id = self._category_filter.currentData()
        products = self._context.products.list_products(
            category_id=category_id,
            include_deleted=self._show_deleted.isChecked(),
        )
        categories_by_id = {c.id: c.name for c in self._context.categories.list_categories()}

        if not products:
            has_filter = category_id is not None or self._show_deleted.isChecked()
            set_table_placeholder(
                self._table,
                "محصولی مطابق فیلترها یافت نشد" if has_filter else "هنوز محصولی ثبت نشده است",
            )
            return

        self._table.setRowCount(len(products))
        for row, product in enumerate(products):
            image_path = self._context.products.resolve_image_path(product)
            icon_item = QTableWidgetItem()
            if image_path:
                icon_item.setIcon(QIcon(str(image_path)))
            icon_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self._table.setItem(row, 0, icon_item)

            name_item = QTableWidgetItem(product.name)
            name_item.setData(0x0100, product.id)
            self._table.setItem(row, 1, name_item)
            self._table.setItem(row, 2, QTableWidgetItem(categories_by_id.get(product.category_id, "—")))
            self._table.setItem(row, 3, QTableWidgetItem(format_money(product.price)))
            status = QTableWidgetItem(
                "فعال" if (product.is_active and not product.is_deleted)
                else ("حذف‌شده" if product.is_deleted else "غیرفعال")
            )
            status.setData(Qt.ItemDataRole.UserRole + 1, product)
            self._table.setItem(row, 4, status)

            actions = QWidget()
            layout = QHBoxLayout(actions)
            layout.setContentsMargins(4, 2, 4, 2)
            layout.setSpacing(6)
            edit_btn = QPushButton("ویرایش")
            edit_btn.clicked.connect(partial(self._edit_product, product.id))
            layout.addWidget(edit_btn)
            if product.is_deleted:
                restore_btn = QPushButton("بازیابی")
                restore_btn.clicked.connect(partial(self._restore_product, product.id))
                layout.addWidget(restore_btn)
            else:
                toggle_btn = QPushButton("غیرفعال" if product.is_active else "فعال")
                toggle_btn.clicked.connect(partial(self._toggle_active, product.id, not product.is_active))
                layout.addWidget(toggle_btn)
                delete_btn = QPushButton("حذف")
                delete_btn.setObjectName("Danger")
                delete_btn.clicked.connect(partial(self._delete_product, product.id, product.name))
                layout.addWidget(delete_btn)
            layout.addStretch(1)
            self._table.setCellWidget(row, 5, actions)
            self._table.setRowHeight(row, 52)

    # -- actions ---------------------------------------------------------------------

    def _selected_product_id(self) -> int | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 1)
        return int(item.data(0x0100)) if item else None

    def _add_product(self) -> None:
        try:
            dialog = ProductDialog(self._context, parent=self)
        except Exception as exc:  # noqa: BLE001 — the button must never look dead
            show_error(self, f"باز کردن فرم محصول ممکن نشد: {exc}")
            return
        if dialog.exec():
            self._reload()

    def _edit_selected(self) -> None:
        product_id = self._selected_product_id()
        if product_id is None:
            return
        self._open_edit_dialog(product_id)

    def _edit_product(self, product_id: int) -> None:
        self._open_edit_dialog(product_id)

    def _open_edit_dialog(self, product_id: int) -> None:
        try:
            product = self._context.products.get_product(product_id)
            dialog = ProductDialog(self._context, product=product, parent=self)
        except FastroError as exc:
            # a failed lookup must never look like a dead button
            show_error(self, str(exc))
            return
        except Exception as exc:  # noqa: BLE001 — ditto: visible message, no silence
            show_error(self, f"باز کردن فرم ویرایش ممکن نشد: {exc}")
            return
        if dialog.exec():
            self._reload()

    def _toggle_active(self, product_id: int, active: bool) -> None:
        try:
            self._context.products.set_active(product_id, active)
        except FastroError as exc:
            show_error(self, str(exc))
        self._reload()

    def _delete_product(self, product_id: int, name: str) -> None:
        if not ask_confirm(
            self, "حذف محصول",
            f"«{name}» حذف شود؟\nسوابق سفارش‌های قبلی حفظ می‌شود و محصول بعداً قابل بازیابی است.",
        ):
            return
        try:
            self._context.products.delete_product(product_id)
        except FastroError as exc:
            show_error(self, str(exc))
        self._reload()

    def _restore_product(self, product_id: int) -> None:
        try:
            self._context.products.restore_product(product_id)
            show_info(self, "محصول بازیابی شد.")
        except FastroError as exc:
            show_error(self, str(exc))
        self._reload()

    def _move(self, direction: int) -> None:
        product_id = self._selected_product_id()
        if product_id is None:
            show_error(self, "ابتدا یک محصول را از جدول انتخاب کنید.", title="راهنما")
            return
        try:
            self._context.products.move(product_id, direction)
        except FastroError as exc:
            show_error(self, str(exc))
        self._reload()
