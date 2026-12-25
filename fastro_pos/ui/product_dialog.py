"""Add/edit product form."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from ..errors import FastroError
from ..models.product import Product
from ..utils.formatting import format_grouped, to_latin_digits
from .widgets import dialog_buttons, show_error


class ProductDialog(QDialog):
    def __init__(self, context, product: Product | None = None, parent=None) -> None:
        super().__init__(parent)
        self._context = context
        self._product = product
        self._image_source: Path | None = None
        self._remove_image = False
        # Every edit opens a brand-new form: once closed, the dialog frees
        # itself instead of lingering as a hidden child of the page, so no
        # state from a previous edit can leak into the next one.
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("ویرایش محصول" if product else "محصول جدید")
        self.setMinimumWidth(440)

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._name = QLineEdit()
        form.addRow("نام محصول:", self._name)

        # Price input groups every three digits WHILE TYPING (like the
        # printed receipt: ۳۵۰,۰۰۰) so amounts can't be misread. A plain
        # line edit replaces QSpinBox: the spinbox's locale-dependent group
        # separator broke manual entry on Persian-locale Windows (values
        # silently mis-parsed after the first save).
        price_row = QHBoxLayout()
        self._price = QLineEdit()
        self._price.setPlaceholderText("مثلاً 350,000")
        self._price.textChanged.connect(self._format_price)
        price_row.addWidget(self._price, 1)
        unit = QLabel("ریال")
        unit.setObjectName("muted")
        price_row.addWidget(unit)
        form.addRow("قیمت (ریال):", price_row)

        self._category = QComboBox()
        for category in context.categories.list_categories():
            self._category.addItem(category.name, category.id)
        form.addRow("دسته‌بندی:", self._category)

        self._active = QCheckBox("فعال (قابل فروش)")
        self._active.setChecked(True)
        form.addRow("وضعیت:", self._active)

        image_row = QHBoxLayout()
        self._preview = QLabel("بدون تصویر")
        self._preview.setFixedSize(110, 90)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setStyleSheet("background: #F1F3F7; border-radius: 8px;")
        image_row.addWidget(self._preview)
        image_buttons = QVBoxLayout()
        pick = QPushButton("انتخاب تصویر…")
        pick.clicked.connect(self._pick_image)
        clear = QPushButton("حذف تصویر")
        clear.clicked.connect(self._clear_image)
        image_buttons.addWidget(pick)
        image_buttons.addWidget(clear)
        image_buttons.addStretch(1)
        image_row.addLayout(image_buttons, 1)
        form.addRow("تصویر:", image_row)
        root.addLayout(form)

        buttons = dialog_buttons(self, "ذخیره")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        if product:
            self._name.setText(product.name)
            self._price.setText(format_grouped(product.price))
            index = self._category.findData(product.category_id)
            self._category.setCurrentIndex(max(0, index))
            self._active.setChecked(product.is_active)
            path = context.products.resolve_image_path(product)
            if path:
                self._show_preview(path)

    def _format_price(self, text: str) -> None:
        """Re-render the price with a comma after every three digits."""
        digits = "".join(ch for ch in to_latin_digits(text) if ch.isdigit())
        formatted = format_grouped(int(digits)) if digits else ""
        if formatted == text:
            return
        self._price.blockSignals(True)
        self._price.setText(formatted)
        self._price.blockSignals(False)
        self._price.setCursorPosition(len(formatted))

    def _price_value(self) -> int:
        digits = "".join(ch for ch in to_latin_digits(self._price.text()) if ch.isdigit())
        return int(digits) if digits else 0

    def _pick_image(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "انتخاب تصویر محصول", "",
            "تصاویر (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if path:
            self._image_source = Path(path)
            self._remove_image = False
            self._show_preview(self._image_source)

    def _clear_image(self) -> None:
        self._image_source = None
        self._remove_image = True
        self._preview.setPixmap(QPixmap())
        self._preview.setText("بدون تصویر")

    def _show_preview(self, path: Path) -> None:
        image = QImage(str(path))
        if image.isNull():
            return
        scaled = image.scaled(104, 84, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        # PySide6 ≥6.7 removed setPixmap's implicit QImage→QPixmap conversion:
        # passing the QImage directly raises TypeError, which (thrown during
        # __init__) killed the whole edit dialog for any product that had an
        # image — the edit button looked dead with no message at all.
        self._preview.setPixmap(QPixmap.fromImage(scaled))

    def _save(self) -> None:
        data = self._category.currentData()
        if data is None:
            show_error(self, "دسته‌بندی‌ای برای انتخاب وجود ندارد؛ ابتدا در بخش «دسته‌ها» یک دسته بسازید.")
            return
        try:
            self._context.products.save_product(
                product_id=self._product.id if self._product else None,
                name=self._name.text(),
                price=self._price_value(),
                category_id=int(data),
                is_active=self._active.isChecked(),
                image_source=self._image_source,
                remove_image=self._remove_image,
            )
        except FastroError as exc:
            show_error(self, str(exc))
            return
        except Exception as exc:  # noqa: BLE001 — a locked image file (Windows) or
            # any unexpected failure must show a message and keep the form
            # usable; a silent dead save button is what broke re-editing.
            show_error(self, f"ذخیره انجام نشد: {exc}")
            return
        self.accept()
