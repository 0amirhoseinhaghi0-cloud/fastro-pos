"""Unified inline SVG icon set (single stroke style, tintable)."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

from .theme import ACCENT

_TEMPLATES: dict[str, str] = {
    "order": "<path d='M6 3h12v18l-2-1.5L14 21l-2-1.5L10 21l-2-1.5L6 21z'/><path d='M9 8h6M9 12h6'/>",
    "products": "<path d='M21 8l-9-5-9 5v8l9 5 9-5z'/><path d='M3 8l9 5 9-5M12 13v8'/>",
    "history": "<circle cx='12' cy='12' r='9'/><path d='M12 7v5l3 3'/>",
    "reports": "<path d='M5 20V11M11 20V5M17 20v-7'/><path d='M3 20h18'/>",
    "settings": "<circle cx='12' cy='12' r='3.2'/><path d='M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5 5l2.1 2.1M16.9 16.9L19 19M19 5l-2.1 2.1M7.1 16.9L5 19'/>",
    "plus": "<path d='M12 5v14M5 12h14'/>",
    "edit": "<path d='M4 20l4.5-1L20.5 7a2.1 2.1 0 0 0-3-3L5.5 16z'/>",
    "trash": "<path d='M4 7h16M9 7V4h6v3M6.5 7l1 14h9l1-14M10 11v6M14 11v6'/>",
    "print": "<path d='M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 14h12v7H6z'/>",
    "search": "<circle cx='11' cy='11' r='7'/><path d='M21 21l-4.3-4.3'/>",
    "up": "<path d='M18 15l-6-6-6 6'/>",
    "down": "<path d='M6 9l6 6 6-6'/>",
    "folder": "<path d='M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/>",
    "backup": "<path d='M12 3v12M7 10l5 5 5-5M4 21h16'/>",
    "restore": "<path d='M12 21V9M7 14l5-5 5 5M4 3h16'/>",
    "refresh": "<path d='M21 12a9 9 0 1 1-2.6-6.4M21 3v6h-6'/>",
    "image": "<rect x='3' y='5' width='18' height='14' rx='2'/><circle cx='9' cy='10' r='1.6'/><path d='M5 18l5-5 3 3 3-3 3 3'/>",
    "close": "<path d='M6 6l12 12M18 6L6 18'/>",
}


def icon(name: str, color: str = "#667085") -> QIcon:
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' width='24' height='24'>"
        f"<g fill='none' stroke='{color}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>{_TEMPLATES[name]}</g>"
        "</svg>"
    )
    pixmap = QPixmap()
    pixmap.loadFromData(QByteArray(svg.encode("utf-8")), "image/svg")
    return QIcon(pixmap)


def app_logo_pixmap(size: int = 48) -> QPixmap:
    """Rounded accent tile with the F monogram — the app's brand mark.

    Drawn with QPainter (no external asset), high-contrast by design so it
    stays legible next to the app title in the sidebar and in the title bar.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    radius = max(6, round(size * 0.26))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ACCENT))
    painter.drawRoundedRect(0, 0, size, size, radius, radius)
    painter.setPen(QColor("#FFFFFF"))
    font = QFont("Vazirmatn")
    font.setBold(True)
    font.setPixelSize(round(size * 0.62))
    painter.setFont(font)
    painter.drawText(pixmap.rect().adjusted(0, -round(size * 0.05), 0, 0), Qt.AlignmentFlag.AlignCenter, "F")
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    """Window/taskbar icon: the brand mark at several resolutions."""
    icon_obj = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon_obj.addPixmap(app_logo_pixmap(size))
    return icon_obj
