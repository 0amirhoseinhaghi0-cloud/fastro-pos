"""Product card for the ordering grid (image, name, price, availability)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from ..models.product import Product
from ..utils.formatting import format_money, format_count
from .theme import ACCENT, DANGER


class ProductCard(QFrame):
    """Clickable product tile; re-clicking adds one more to the invoice."""

    clicked = Signal(int)  # product id

    WIDTH = 158
    HEIGHT = 198
    IMAGE_W, IMAGE_H = 120, 86

    def __init__(self, product: Product, image_path: Path | None) -> None:
        super().__init__()
        self.setObjectName("ProductCard")
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._product = product
        self._available = product.is_active and not product.is_deleted

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        image_label = QLabel()
        image_label.setFixedSize(self.IMAGE_W, self.IMAGE_H)
        image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        source = self._load_image(image_path)
        image_label.setPixmap(source)
        layout.addWidget(image_label, 0, Qt.AlignmentFlag.AlignCenter)

        self._name = QLabel(product.name)
        self._name.setWordWrap(True)
        self._name.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self._name.setFixedHeight(42)
        self._name.setStyleSheet("font-weight: bold; border: none; background: transparent;")
        layout.addWidget(self._name)

        self._price = QLabel(format_money(product.price) + " ریال")
        self._price.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._price.setStyleSheet("color: #667085; border: none; background: transparent;")
        layout.addWidget(self._price)

        self._badge = QLabel()
        self._badge.setObjectName("Badge")
        # inline sheet (highest priority) so the red pill survives any cascade quirk
        self._badge.setStyleSheet(
            f"background: {ACCENT}; color: white; border-radius: 12px;"
            "min-width: 24px; max-height: 24px; padding: 1px; font-weight: bold;"
        )
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge.hide()
        self._badge.setParent(self)

        if not self._available:
            overlay = QLabel("ناموجود")
            overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            overlay.setStyleSheet(
                f"color: {DANGER}; font-weight: bold; border: none; background: transparent;"
            )
            layout.addWidget(overlay)
            self.setCursor(Qt.CursorShape.ForbiddenCursor)

    # -- rendering helpers -------------------------------------------------------

    CORNER_RADIUS = 10  # soft image corners

    def _load_image(self, image_path: Path | None):
        """Load product image scaled with rounded corners; fall back to a
        neutral gray tile, and grayscale + dim unavailable products."""
        from PySide6.QtGui import QPixmap

        size = self.IMAGE_W, self.IMAGE_H
        if image_path and Path(image_path).is_file():
            image = QImage(str(image_path))
            if not image.isNull():
                if not self._available:
                    image = image.convertToFormat(QImage.Format.Format_Grayscale8)
                image = image.scaled(
                    *size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                if not self._available:
                    painter = QPainter(image)
                    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                    painter.fillRect(image.rect(), Qt.GlobalColor.gray)
                    painter.end()
                return self._rounded(image)
        return self._rounded_placeholder()

    def _rounded(self, image: QImage) -> QPixmap:
        """Paint ``image`` clipped to a rounded-rect path."""
        w, h = image.width(), image.height()
        out = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(w), float(h), self.CORNER_RADIUS, self.CORNER_RADIUS)
        painter.setClipPath(path)
        painter.drawImage(0, 0, image)
        painter.end()
        return QPixmap.fromImage(out)

    def _rounded_placeholder(self) -> QPixmap:
        w, h = self.IMAGE_W, self.IMAGE_H
        out = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(w), float(h), self.CORNER_RADIUS, self.CORNER_RADIUS)
        painter.fillPath(path, QColor(0xFF, 0xEC, 0xEF, 0xF4))
        painter.end()
        return QPixmap.fromImage(out)

    # -- state -------------------------------------------------------------------

    def product_id(self) -> int:
        return int(self._product.id)

    def set_selected(self, quantity: int | None) -> None:
        """Highlight when the product is in the current invoice."""
        if quantity:
            # NOTE: QSS parses "#RRGGBBAA" as "#AARRGGBB", so an alpha suffix
            # on the hex color yields a wrong, dark color — use rgba() instead.
            r, g, b = (int(ACCENT[i:i + 2], 16) for i in (1, 3, 5))
            self.setStyleSheet(
                f"QFrame#ProductCard {{ border: 2px solid {ACCENT};"
                f" border-radius: 14px; background: rgba({r}, {g}, {b}, 8%); }}"
            )
            self._badge.setText(format_count(quantity))
            self._badge.adjustSize()
            self._badge.move(self.WIDTH - 34, 6)
            self._badge.show()
        else:
            self.setStyleSheet("")
            self._badge.hide()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if self._available and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.product_id())
        super().mousePressEvent(event)
