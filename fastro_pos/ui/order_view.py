"""Ordering page — the heart of the app: categories, product grid, invoice."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..errors import FastroError
from ..models.product import Product
from ..services.print_service import PrintService
from ..utils.formatting import format_count, format_money
from .cart_widget import CartWidget
from .product_card import ProductCard
from .theme import PANEL
from .widgets import FlowLayout, Toast, show_error, show_warning

_SORT_OPTIONS = (
    ("default", "مرتب‌سازی: پیش‌فرض"),
    ("name", "مرتب‌سازی: نام"),
    ("price_asc", "مرتب‌سازی: ارزان‌ترین"),
    ("price_desc", "مرتب‌سازی: گران‌ترین"),
    ("best_selling", "مرتب‌سازی: پرفروش‌ترین"),
)


class OrderPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self._context = context
        self._products: list[Product] = []
        self._categories = []
        self._cards: dict[int, ProductCard] = {}
        self._cart: dict[int, int] = {}
        self._active_category: int | None = None
        self._placing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        # -- top bar: search + sort + category management ------------------------
        top = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText("جستجوی سریع محصول…")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filters)
        top.addWidget(self._search, 1)

        self._sort = QComboBox()
        for _key, label in _SORT_OPTIONS:
            self._sort.addItem(label)
        self._sort.currentIndexChanged.connect(lambda _i: self._apply_filters())
        top.addWidget(self._sort)

        manage_btn = QPushButton("مدیریت دسته‌ها")
        manage_btn.clicked.connect(self._manage_categories)
        top.addWidget(manage_btn)
        root.addLayout(top)

        # -- category chips ---------------------------------------------------------
        self._chips_host = QWidget()
        self._chips_layout = QHBoxLayout(self._chips_host)
        self._chips_layout.setContentsMargins(0, 0, 0, 0)
        self._chips_layout.setSpacing(8)
        self._chip_group = QButtonGroup(self)
        self._chip_group.setExclusive(True)
        chips_scroll = QScrollArea()
        chips_scroll.setWidgetResizable(True)
        chips_scroll.setFixedHeight(52)
        chips_scroll.setWidget(self._chips_host)
        chips_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        root.addWidget(chips_scroll)

        # -- body: cart (right in RTL) + product grid ---------------------------------
        body = QHBoxLayout()
        body.setSpacing(12)
        self._cart_widget = CartWidget()
        self._cart_widget.quantity_changed.connect(self._change_quantity)
        self._cart_widget.removed.connect(self._remove_product)
        self._cart_widget.cleared.connect(self._clear_cart)
        self._cart_widget.placed.connect(self._place_order)
        body.addWidget(self._cart_widget)

        grid_scroll = QScrollArea()
        grid_scroll.setWidgetResizable(True)
        grid_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self._grid_host = QWidget()
        self._grid_layout = FlowLayout(self._grid_host, spacing=12)
        self._grid_host.setStyleSheet(f"background: {PANEL};")
        grid_scroll.setWidget(self._grid_host)
        body.addWidget(grid_scroll, 1)
        root.addLayout(body)

        # empty-state hint: no products, or no search match (floats over the grid)
        self._grid_empty = QLabel("", self._grid_host)
        self._grid_empty.setObjectName("muted")
        self._grid_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._grid_empty.setWordWrap(True)
        self._grid_empty.hide()

        # non-blocking success confirmation (floats over the page, auto-hides)
        self._toast = Toast(self)

    # -- data refresh ------------------------------------------------------------------

    def refresh(self) -> None:
        self._categories = self._context.categories.list_categories()
        self._rebuild_chips()
        self._load_products()

    def _rebuild_chips(self) -> None:
        for chip in list(self._chips_host.findChildren(QPushButton)):
            self._chip_group.removeButton(chip)
            chip.hide()
            chip.deleteLater()
        while self._chips_layout.count():
            self._chips_layout.takeAt(0)

        all_chip = QPushButton("همه محصولات")
        all_chip.setObjectName("Chip")
        all_chip.setCheckable(True)
        all_chip.setChecked(self._active_category is None)
        all_chip.clicked.connect(lambda: self._select_category(None))
        self._chip_group.addButton(all_chip)
        self._chips_layout.addWidget(all_chip)

        for category in self._categories:
            chip = QPushButton(category.name)
            chip.setObjectName("Chip")
            chip.setCheckable(True)
            chip.setChecked(self._active_category == category.id)
            chip.clicked.connect(
                lambda _=False, cid=category.id: self._select_category(cid)
            )
            self._chip_group.addButton(chip)
            self._chips_layout.addWidget(chip)
        self._chips_layout.addStretch(1)

    def _select_category(self, category_id: int | None) -> None:
        self._active_category = category_id
        self._load_products()

    def _load_products(self) -> None:
        self._products = self._context.products.list_products(
            category_id=self._active_category,
            sort=self._sort_key(),
        )
        self._rebuild_grid()
        self._apply_filters()

    def _sort_key(self) -> str:
        return _SORT_OPTIONS[self._sort.currentIndex()][0]

    def _rebuild_grid(self) -> None:
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()  # gone immediately; deleteLater frees it later
                widget.deleteLater()
        self._cards.clear()
        for product in self._products:
            image = self._context.products.resolve_image_path(product)
            card = ProductCard(product, image)
            card.clicked.connect(self._on_card_clicked)
            self._grid_layout.addWidget(card)
            self._cards[int(product.id)] = card
        self._refresh_card_states()

    def _apply_filters(self) -> None:
        query = self._search.text().strip()
        sort_key = self._sort_key()
        if not query and sort_key == "default":
            self._set_cards_visible(True)
            self._update_grid_empty_state()
            return
        products = self._context.products.list_products(
            category_id=self._active_category,
            search=query or None,
            sort=sort_key,
        )
        visible = {int(p.id) for p in products}
        for product_id, card in self._cards.items():
            card.setVisible(product_id in visible)
        self._update_grid_empty_state()

    def _update_grid_empty_state(self) -> None:
        """Centered hint when the grid is empty (no products / no search hit)."""
        visible = sum(1 for card in self._cards.values() if card.isVisibleTo(self._grid_host))
        if not self._products:
            self._grid_empty.setText("محصولی ثبت نشده است؛ از صفحه «محصولات» اضافه کنید")
        elif visible == 0 and self._cards:
            self._grid_empty.setText("محصولی مطابق جست‌وجوی شما یافت نشد")
        else:
            self._grid_empty.hide()
            return
        rect = self._grid_host.rect()
        width = max(220, rect.width() - 48)
        self._grid_empty.setGeometry(
            max(0, (rect.width() - width) // 2),
            max(8, (rect.height() - self._grid_empty.sizeHint().height()) // 2),
            width,
            max(48, self._grid_empty.sizeHint().height()),
        )
        self._grid_empty.show()
        self._grid_empty.raise_()

    def _set_cards_visible(self, visible: bool) -> None:
        for card in self._cards.values():
            card.setVisible(visible)

    # -- cart logic ------------------------------------------------------------------------

    def _on_card_clicked(self, product_id: int) -> None:
        self._cart[product_id] = self._cart.get(product_id, 0) + 1
        self._refresh_cart()

    def _change_quantity(self, product_id: int, delta: int) -> None:
        quantity = self._cart.get(product_id, 0) + delta
        if quantity <= 0:
            self._cart.pop(product_id, None)
        else:
            self._cart[product_id] = quantity
        self._refresh_cart()

    def _remove_product(self, product_id: int) -> None:
        self._cart.pop(product_id, None)
        self._refresh_cart()

    def _clear_cart(self) -> None:
        if not self._cart:
            return
        self._cart.clear()
        self._refresh_cart()

    def _cart_entries(self) -> list[tuple[Product, int]]:
        by_id = {int(p.id): p for p in self._products}
        entries: list[tuple[Product, int]] = []
        for product_id, quantity in self._cart.items():
            product = by_id.get(product_id)
            if product is None:  # product filtered out; fetch fresh
                product = self._context.products.get_product(product_id)
            entries.append((product, quantity))
        return entries

    def _refresh_cart(self) -> None:
        entries = self._cart_entries()
        self._cart_widget.set_entries(entries)
        self._cart_widget.set_has_items(bool(entries))
        self._refresh_card_states()

    def _refresh_card_states(self) -> None:
        for product_id, card in self._cards.items():
            card.set_selected(self._cart.get(product_id))

    # -- place order ------------------------------------------------------------------------

    def _place_order(self) -> None:
        if self._placing or not self._cart:
            return
        self._placing = True
        self._cart_widget.set_busy(True)
        try:
            from ..models.order import CartItem

            items = [CartItem(pid, qty) for pid, qty in self._cart.items()]
            order = self._context.orders.place_order(items)
        except FastroError as exc:
            self._placing = False
            self._cart_widget.set_busy(False)
            show_error(self, str(exc))
            self._refresh_cart()  # drop products that are no longer available
            return

        printed = False
        error_text = ""
        try:
            self._context.printing.print_order(int(order.id))
            printed = True
        except FastroError as exc:
            error_text = str(exc)

        self._placing = False
        self._cart_widget.set_busy(False)
        self._cart.clear()
        self._refresh_cart()
        self.refresh()  # update availability/sort (best-selling) + counters

        if printed:
            # success must not block the flow: a toast, no modal, no click
            self._toast.show_message(
                f"سفارش {format_count(order.daily_number)} ثبت و چاپ شد"
                f" — مبلغ: {format_money(order.total_amount)} ریال"
            )
        else:
            # print failure stays a clear, acknowledged warning (order kept)
            show_warning(
                self,
                f"سفارش {format_count(order.daily_number)} ثبت شد، اما چاپ انجام نشد:\n{error_text}\n\n"
                "فاکتور در سوابق باقی مانده است؛ می‌توانید از صفحه «سوابق سفارش‌ها» دوباره چاپ کنید.",
                title="ثبت سفارش",
            )

    def _manage_categories(self) -> None:
        from .category_dialog import CategoryDialog

        dialog = CategoryDialog(self._context, self)
        dialog.changed.connect(self.refresh)
        dialog.exec()
