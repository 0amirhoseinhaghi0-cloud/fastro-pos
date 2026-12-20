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
    QSpinBox,
    QVBoxLayout,
)

from ..errors import FastroError
from ..models.product import Product
from .widgets import dialog_buttons, show_error


class ProductDialog(QDialog):
    def __init__(self, context, product: Product | None = None, parent=None) -> None:
        super().__init__(parent)
        self._context = context
        self._product = product
        self._image_source: Path | None = None
        self._remove_image = False
        self.setWindowTitle("ویرایش محصول" if product else "محصول جدید")
        self.setMinimumWidth(440)

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._name = QLineEdit()
        form.addRow("نام محصول:", self._name)

        self._price = QSpinBox()
        self._price.setRange(0, 999_999_999)
        self._price.setGroupSeparatorShown(True)
        self._price.setSuffix(" ریال")
        form.addRow("قیمت (ریال):", self._price)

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
            self._price.setValue(product.price)
            index = self._category.findData(product.category_id)
            self._category.setCurrentIndex(max(0, index))
            self._active.setChecked(product.is_active)
            path = context.products.resolve_image_path(product)
            if path:
                self._show_preview(path)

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
        self._preview.setPixmap(
            image.scaled(104, 84, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        )

    def _save(self) -> None:
        try:
            self._context.products.save_product(
                product_id=self._product.id if self._product else None,
                name=self._name.text(),
                price=self._price.value(),
                category_id=int(self._category.currentData()),
                is_active=self._active.isChecked(),
                image_source=self._image_source,
                remove_image=self._remove_image,
            )
        except FastroError as exc:
            show_error(self, str(exc))
            return
        self.accept()
