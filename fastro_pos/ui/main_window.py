from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..config.constants import APP_NAME
from .history_view import HistoryPage
from .icons import app_logo_pixmap, icon
from .order_view import OrderPage
from .products_view import ProductsPage
from .reports_view import ReportsPage
from .settings_view import SettingsPage
from .theme import SIDEBAR_BG


class MainWindow(QMainWindow):
    """Composition root for the UI: sidebar + stacked pages."""

    def __init__(self, context) -> None:
        super().__init__()
        self._context = context
        self.setWindowTitle(f"{context.settings.restaurant_name()} — {APP_NAME}")
        # 1024×640 covers small POS terminals / netbook screens (e.g. 1024×768)
        self.setMinimumSize(1024, 640)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        layout.addWidget(self._build_sidebar())

        self._stack = QStackedWidget()
        self._order_page = OrderPage(context)
        self._products_page = ProductsPage(context)
        self._history_page = HistoryPage(context)
        self._reports_page = ReportsPage(context)
        self._settings_page = SettingsPage(context)
        self._pages = (
            (self._order_page, "سفارش‌گیری", "order"),
            (self._products_page, "محصولات", "products"),
            (self._history_page, "سوابق سفارش‌ها", "history"),
            (self._reports_page, "گزارش‌ها", "reports"),
            (self._settings_page, "تنظیمات", "settings"),
        )
        for page, _label, _icon_name in self._pages:
            self._stack.addWidget(page)
        layout.addWidget(self._stack, 1)

        for index, (_page, label, icon_name) in enumerate(self._pages):
            self._nav.addItem(label)
            self._nav.item(index).setIcon(icon(icon_name, color="#E8EBF0"))

        self._nav.currentRowChanged.connect(self._switch_page)
        self._nav.setCurrentRow(0)

    # -- sidebar ---------------------------------------------------------------------------

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(210)
        sidebar.setStyleSheet(f"QFrame#Sidebar {{ background: {SIDEBAR_BG}; border: none; }}")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 18, 12, 12)
        layout.setSpacing(8)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(app_logo_pixmap(40))
        logo.setFixedSize(40, 40)
        brand.addWidget(logo)
        title = QLabel("FastRO POS")
        title.setObjectName("AppTitle")
        brand.addWidget(title, 1)
        layout.addLayout(brand)
        layout.addSpacing(14)

        self._nav = QListWidget()
        self._nav.setObjectName("NavList")
        self._nav.setIconSize(QSize(22, 22))
        layout.addWidget(self._nav, 1)
        return sidebar

    def _switch_page(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        page = self._pages[index][0]
        if hasattr(page, "refresh"):
            page.refresh()

    # -- misc --------------------------------------------------------------------------------

    def update_title(self) -> None:
        self.setWindowTitle(f"{self._context.settings.restaurant_name()} — {APP_NAME}")

    def refresh_all(self) -> None:
        for page, _label, _icon_name in self._pages:
            if hasattr(page, "refresh"):
                page.refresh()
