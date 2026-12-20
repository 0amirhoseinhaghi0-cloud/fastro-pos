"""Category management dialog (add/rename/reorder/move&delete)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ..errors import CategoryInUseError, FastroError
from .widgets import ask_confirm, show_error


class CategoryDialog(QDialog):
    changed = Signal()

    def __init__(self, context, parent=None) -> None:
        super().__init__(parent)
        self._context = context
        self.setWindowTitle("مدیریت دسته‌بندی‌ها")
        self.setMinimumSize(460, 460)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self._list = QListWidget()
        self._list.setObjectName("CatList")
        layout.addWidget(self._list, 1)

        buttons_row1 = QHBoxLayout()
        add_btn = QPushButton("افزودن دسته")
        add_btn.setObjectName("Primary")
        add_btn.clicked.connect(self._add)
        edit_btn = QPushButton("ویرایش نام")
        edit_btn.clicked.connect(self._rename)
        delete_btn = QPushButton("حذف")
        delete_btn.setObjectName("Danger")
        delete_btn.clicked.connect(self._delete)
        buttons_row1.addWidget(add_btn)
        buttons_row1.addWidget(edit_btn)
        buttons_row1.addWidget(delete_btn)
        layout.addLayout(buttons_row1)

        buttons_row2 = QHBoxLayout()
        up_btn = QPushButton("انتقال به بالا")
        up_btn.clicked.connect(lambda: self._move(-1))
        down_btn = QPushButton("انتقال به پایین")
        down_btn.clicked.connect(lambda: self._move(+1))
        buttons_row2.addWidget(up_btn)
        buttons_row2.addWidget(down_btn)
        buttons_row2.addStretch(1)
        layout.addLayout(buttons_row2)

        hint = QLabel("حذف دسته‌بندی دارای محصولات فقط پس از انتقال محصولات به دسته دیگر امکان‌پذیر است.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        close_btn = QPushButton("بستن")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

        self._reload()

    def _reload(self) -> None:
        self._list.clear()
        for category in self._context.categories.list_categories():
            item = QListWidgetItem(f"{category.name}  ({category.product_count} محصول)")
            item.setData(0x0100, category.id)  # UserRole
            self._list.addItem(item)

    def _selected_id(self) -> int | None:
        item = self._list.currentItem()
        return int(item.data(0x0100)) if item else None

    def _add(self) -> None:
        name, ok = QInputDialog.getText(self, "دسته جدید", "نام دسته‌بندی:")
        if not ok:
            return
        try:
            self._context.categories.create(name)
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._reload()
        self.changed.emit()

    def _rename(self) -> None:
        category_id = self._selected_id()
        if category_id is None:
            return
        category = self._context.categories.list_categories()
        current_name = next((c.name for c in category if c.id == category_id), "")
        name, ok = QInputDialog.getText(
            self, "ویرایش نام", "نام جدید:", text=current_name
        )
        if not ok:
            return
        try:
            self._context.categories.rename(category_id, name)
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._reload()
        self.changed.emit()

    def _move(self, direction: int) -> None:
        category_id = self._selected_id()
        if category_id is None:
            return
        try:
            self._context.categories.move(category_id, direction)
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._reload()
        self.changed.emit()

    def _delete(self) -> None:
        category_id = self._selected_id()
        if category_id is None:
            return
        try:
            self._context.categories.delete(category_id)
        except CategoryInUseError as exc:
            if not ask_confirm(
                self,
                "انتقال محصولات",
                f"{exc}\n\nآیا می‌خواهید محصولات به دسته دیگری منتقل و سپس دسته حذف شود؟",
            ):
                return
            target = self._choose_target_category(exclude=category_id)
            if target is None:
                return
            try:
                self._context.categories.delete(category_id, move_products_to=target)
            except FastroError as inner:
                show_error(self, str(inner))
                return
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self._reload()
        self.changed.emit()

    def _choose_target_category(self, exclude: int) -> int | None:
        others = [c for c in self._context.categories.list_categories() if c.id != exclude]
        if not others:
            show_error(self, "دسته دیگری برای انتقال محصولات وجود ندارد؛ ابتدا یک دسته جدید بسازید.")
            return None
        names = [c.name for c in others]
        choice, ok = QInputDialog.getItem(
            self, "دسته مقصد", "محصولات به کدام دسته منتقل شود؟", names, 0, False
        )
        if not ok:
            return None
        return int(next(c.id for c in others if c.name == choice))
