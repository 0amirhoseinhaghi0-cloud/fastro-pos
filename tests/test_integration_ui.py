"""End-to-end UI flow test (offscreen): card clicks → place → print → void."""
from __future__ import annotations

import pytest

from fastro_pos.models.order import CartItem

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def patched_dialogs(monkeypatch):
    """Silence modal message boxes inside the pages under test."""
    from fastro_pos.ui import order_view, products_view

    for module in (order_view, products_view):
        monkeypatch.setattr(module, "show_info", lambda *a, **k: None, raising=False)
        monkeypatch.setattr(module, "show_warning", lambda *a, **k: None, raising=False)
        monkeypatch.setattr(module, "show_error", lambda *a, **k: None, raising=False)


def _setup_printer(context, tmp_path):
    context.settings.set("printer_name", f"file:{tmp_path / 'ui_print.bin'}")


def test_full_order_flow_through_ui(context, qapp, tmp_path, patched_dialogs):
    _setup_printer(context, tmp_path)
    cat_id = int(context.categories.list_categories()[0].id)
    burger = context.products.save_product(name="همبرگر", price=250_000, category_id=cat_id)
    drink = context.products.save_product(name="نوشابه", price=80_000, category_id=cat_id)

    from fastro_pos.ui.main_window import MainWindow
    from fastro_pos.models.enums import OrderStatus, PrintStatus

    window = MainWindow(context)
    window._switch_page(0)  # triggers order page refresh → cards built

    order_page = window._order_page
    assert order_page._cards, "product cards must be rendered"
    assert not order_page._cart

    # operator clicks: burger twice, drink once
    order_page._on_card_clicked(int(burger.id))
    order_page._on_card_clicked(int(burger.id))
    order_page._on_card_clicked(int(drink.id))
    assert order_page._cart == {int(burger.id): 2, int(drink.id): 1}
    card = order_page._cards[int(burger.id)]
    assert card._badge.isVisibleTo(card)  # selection state visible

    order_page._place_order()

    orders = context.orders.search_orders()
    assert len(orders) == 1  # exactly one order, double-click safe
    order = orders[0]
    assert order.total_amount == 2 * 250_000 + 80_000
    assert order.daily_number == 0
    assert order.print_status is PrintStatus.PRINTED
    stream = (tmp_path / "ui_print.bin").read_bytes()
    assert stream.startswith(b"\x1b@")

    # quantity down / remove behavior
    order_page._on_card_clicked(int(drink.id))
    order_page._change_quantity(int(drink.id), -1)
    assert int(drink.id) not in order_page._cart

    # void from the history service → excluded from reports
    context.orders.void_order(int(order.id))
    daily = context.reports.daily_report(context.orders.today_jalali())
    assert daily["voided"] == 1 and daily["total_sales"] == 0

    window.close()


def test_main_window_pages_construct(context, qapp):
    from fastro_pos.ui.main_window import MainWindow

    window = MainWindow(context)
    for index in range(window._stack.count()):
        window._nav.setCurrentRow(index)
        assert window._stack.currentWidget() is not None
    window.close()


def test_category_dialog_blocks_delete_with_products(context, qapp, monkeypatch):
    from fastro_pos.ui.category_dialog import CategoryDialog

    cat_id = int(context.categories.list_categories()[0].id)
    context.products.save_product(name="برگر", price=100_000, category_id=cat_id)

    dialog = CategoryDialog(context)
    dialog._list.setCurrentRow(0)
    monkeypatch.setattr("fastro_pos.ui.category_dialog.ask_confirm", lambda *a, **k: False)
    dialog._delete()  # blocked: confirm declined
    assert any(c.id == cat_id for c in context.categories.list_categories())
    dialog.close()


def test_consecutive_orders_without_blocking_modal(context, qapp, tmp_path, patched_dialogs):
    """Success after print must be a toast — operator can place orders back-to-back."""
    from fastro_pos.ui.main_window import MainWindow
    from fastro_pos.utils.formatting import format_count

    _setup_printer(context, tmp_path)
    cat_id = int(context.categories.list_categories()[0].id)
    burger = context.products.save_product(name="برگر دوبل", price=300_000, category_id=cat_id)

    window = MainWindow(context)
    window.show()
    qapp.processEvents()
    window._switch_page(0)
    page = window._order_page

    for expected in range(1, 4):  # three orders in a row, zero clicks to dismiss
        page._on_card_clicked(int(burger.id))
        assert page._cart_widget._place_btn.isEnabled()
        page._place_order()

        orders = context.orders.search_orders()
        assert len(orders) == expected
        assert page._cart == {}  # invoice cleared for the next customer
        assert not page._cart_widget._place_btn.isEnabled()  # empty cart → disabled

        # non-blocking confirmation is visible and shows the order number
        # (daily numbering starts at 0000 → the Nth order of the day is N-1)
        assert page._toast.isVisible()
        assert format_count(expected - 1) in page._toast._label.text()

    assert not page._placing  # no stuck busy state
    window.close()


def test_toast_auto_hides(context, qapp, tmp_path, patched_dialogs):
    from fastro_pos.ui.main_window import MainWindow

    _setup_printer(context, tmp_path)
    cat_id = int(context.categories.list_categories()[0].id)
    product = context.products.save_product(name="سیب‌زمینی", price=90_000, category_id=cat_id)

    window = MainWindow(context)
    window.show()
    qapp.processEvents()
    window._switch_page(0)
    page = window._order_page
    page._on_card_clicked(int(product.id))
    page._place_order()
    assert page._toast.isVisible()
    page._toast._timer.start(50)  # shorten the auto-hide for the test
    QTest.qWait(150)              # let the event loop deliver the timer
    assert not page._toast.isVisible()
    window.close()


def test_monthly_report_cards_show_valid_orders(context, qapp, patched_dialogs):
    """The monthly card must show VALID orders — the fixed registered/valid mix-up."""
    from fastro_pos.ui.reports_view import ReportsPage
    from fastro_pos.utils.formatting import format_count

    cat_id = int(context.categories.list_categories()[0].id)
    burger = context.products.save_product(name="چیزبرگر", price=200_000, category_id=cat_id)
    context.orders.place_order([CartItem(int(burger.id), 1)])
    context.orders.place_order([CartItem(int(burger.id), 2)])
    voided = context.orders.place_order([CartItem(int(burger.id), 10)])
    context.orders.void_order(int(voided.id))

    page = ReportsPage(context)
    page._run_monthly()
    assert page._monthly_cards["سفارش‌های معتبر"].text() == format_count(2)
    assert page._monthly_cards["سفارش‌های ثبت‌شده"].text() == format_count(3)
    page.close()


def test_daily_report_cards_include_average(context, qapp, patched_dialogs):
    from fastro_pos.ui.reports_view import ReportsPage
    from fastro_pos.utils.formatting import format_count, format_money

    cat_id = int(context.categories.list_categories()[0].id)
    burger = context.products.save_product(name="برگر", price=150_000, category_id=cat_id)
    context.orders.place_order([CartItem(int(burger.id), 2)])  # 300,000

    page = ReportsPage(context)
    page._run_daily()
    assert page._daily_cards["سفارش‌های معتبر"].text() == format_count(1)
    assert page._daily_cards["میانگین مبلغ سفارش معتبر (ریال)"].text() == format_money(300_000)
    page.close()


def test_main_window_at_common_resolutions(context, qapp):
    """1366×768 / 1920×1080 laptops and small 1024×640 POS screens all work."""
    from fastro_pos.ui.main_window import MainWindow

    window = MainWindow(context)
    for width, height in ((1920, 1080), (1366, 768), (1024, 640)):
        window.resize(width, height)
        qapp.processEvents()
        for index in range(window._stack.count()):
            window._nav.setCurrentRow(index)
            qapp.processEvents()
            assert window._stack.currentWidget() is not None
        window._switch_page(0)
        qapp.processEvents()
        assert window._order_page._cart_widget._place_btn.isVisibleTo(window)
        # at every tested size the window may not exceed the requested size
        assert window.width() <= max(width, window.minimumWidth())
        assert window.height() <= max(height, window.minimumHeight())
    window.close()


def test_empty_states_are_visible(context, qapp, patched_dialogs):
    """No-search-hit hint on the order grid; placeholder rows in tables."""
    from fastro_pos.ui.history_view import HistoryPage
    from fastro_pos.ui.main_window import MainWindow

    window = MainWindow(context)
    window.show()
    qapp.processEvents()

    # no products at all → grid hint instead of a blank area
    window._switch_page(0)
    page = window._order_page
    qapp.processEvents()
    assert page._grid_empty.isVisibleTo(page)
    assert "ثبت نشده" in page._grid_empty.text()

    # search with no match → different hint
    window._switch_page(1)  # products page first, so the grid gets products
    cat_id = int(context.categories.list_categories()[0].id)
    context.products.save_product(name="سیب‌زمینی", price=90_000, category_id=cat_id)
    window._switch_page(0)
    page._search.setText("قورمه‌سبزی")  # no product contains this
    assert page._grid_empty.isVisibleTo(page)
    assert "یافت نشد" in page._grid_empty.text()
    page._search.setText("")
    assert not page._grid_empty.isVisibleTo(page)

    # empty history table shows a placeholder row
    history = window._history_page
    history._number.setText("۹۹")  # filter that matches nothing
    history._reload()
    assert history._table.rowCount() == 1
    assert "یافت نشد" in history._table.item(0, 0).text()
    history._reset_filters()
    # no orders were placed in this test → the "no orders yet" placeholder stays
    assert history._table.rowCount() == 1
    assert "ثبت نشده" in history._table.item(0, 0).text()
    window.close()
