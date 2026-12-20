"""Full visual-review screenshots: every page + dialogs at real resolutions.

Usage: python scripts/screenshots_full.py [output_dir]
Runs the actual app offscreen with demo data, drives the real pages and
saves PNGs — nothing is mocked, it is the live application UI.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from fastro_pos.config import paths
from fastro_pos.context import AppContext
from fastro_pos.demo_seed import seed_demo
from fastro_pos.ui.main_window import MainWindow
from fastro_pos.ui.theme import apply_theme

OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/home/z/my-project/download/screenshots")
DATA_DIR = Path("/tmp/fastro-demo-data-full")

RESOLUTIONS = [(1920, 1080), (1366, 768), (1024, 640)]
MAIN = (1366, 768)  # captures of all pages/dialogs happen at laptop size


def main() -> int:
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv)
    apply_theme(app, paths.get_asset_dir())

    context = AppContext.create(data_dir=DATA_DIR)
    seed_demo(context)
    # silent printing to a file so auto-print after placing demo orders works
    context.settings.set("printer_name", f"file:{DATA_DIR / 'print.bin'}")

    from fastro_pos.models.order import CartItem

    products = context.products.list_products()
    if len(products) >= 4:
        context.orders.place_order(
            [CartItem(int(products[0].id), 2), CartItem(int(products[3].id), 1)]
        )
        second = context.orders.place_order([CartItem(int(products[1].id), 1)])
        third = context.orders.place_order([CartItem(int(products[2].id), 4)])
        context.orders.void_order(int(second.id))

    window = MainWindow(context)
    steps: list[tuple] = []  # (callable, delay_ms)

    def grab(name: str, widget=None) -> None:
        target = widget or window
        app.processEvents()
        target.grab().save(str(OUT_DIR / name))
        print("saved:", name)

    def at_resolution(size: tuple[int, int], name: str) -> None:
        window.resize(*size)
        window._switch_page(0)
        grab(name)

    def page(index: int) -> None:
        window._switch_page(index)

    def order_with_toast() -> None:
        page(0)
        cards = window._order_page._cards
        product_id = next(iter(cards))
        window._order_page._on_card_clicked(product_id)
        window._order_page._on_card_clicked(product_id)
        window._order_page._place_order()  # success → toast, no modal
        grab("01b-order-toast-1366.png")

    def dialogs() -> None:
        from fastro_pos.ui.category_dialog import CategoryDialog
        from fastro_pos.ui.order_detail_dialog import OrderDetailDialog
        from fastro_pos.ui.product_dialog import ProductDialog

        orders = context.orders.search_orders()
        detail = OrderDetailDialog(context, int(orders[0].id), parent=window)
        detail.resize(720, 560)
        grab("03b-order-detail-1366.png", detail)
        detail.close()

        product_dlg = ProductDialog(context, None, parent=window)
        product_dlg.resize(680, 620)
        grab("07-product-dialog-1366.png", product_dlg)
        product_dlg.close()

        cat_dlg = CategoryDialog(context, window)
        cat_dlg.resize(640, 520)
        grab("06-category-dialog-1366.png", cat_dlg)
        cat_dlg.close()

    def reports_tabs() -> None:
        page(3)
        reports = window._reports_page
        reports._tabs.setCurrentIndex(0)
        reports._run_daily()
        grab("04a-reports-daily-1366.png")
        reports._tabs.setCurrentIndex(1)
        reports._run_monthly()
        grab("04b-reports-monthly-1366.png")
        reports._tabs.setCurrentIndex(2)
        reports._run_products()
        grab("04c-reports-products-1366.png")

    def receipt_sample() -> None:
        from fastro_pos.printing.receipt_renderer import ReceiptRenderer
        from fastro_pos.printing.receipt_data import ReceiptData, ReceiptItem

        orders = context.orders.search_orders()
        data = context.printing.build_receipt_data(orders[0])
        image = ReceiptRenderer(paths.get_asset_dir() / "fonts", data.font_scale).render(data)
        image.convert("RGB").save(str(OUT_DIR / "08-receipt-sample.png"))
        print("saved: 08-receipt-sample.png")

        # stress receipt: long names, huge prices, many items, large font
        long_name = "ساندویچ ویژه مخصوص دو لایه با پنیر چedar قارچ و سس مخصوص خانه"
        stress_items = [
            ReceiptItem(name=long_name, quantity=3, unit_price=98_500_000, line_total=295_500_000),
            ReceiptItem(name="چیزبرگر دوبل پنیر اضافه", quantity=12, unit_price=1_250_000, line_total=15_000_000),
        ] + [
            ReceiptItem(name=f"آیتم سفارش بزرگ شماره {i:02d}", quantity=i, unit_price=75_000, line_total=i * 75_000)
            for i in range(1, 9)
        ]
        stress = ReceiptData(
            restaurant_name="فست‌فود رستوران نمونه بزرگ آریا",
            order_number="۹۹۹۹",
            date_display="۱۴۰۴/۱۰/۲۹",
            time_display="۲۳:۵۹",
            items=stress_items,
            items_count=3 + 12 + sum(i for i in range(1, 9)),
            total_amount=295_500_000 + 15_000_000 + sum(i * 75_000 for i in range(1, 9)),
            footer_message="با تشکر از انتخاب شما — منتظر دیدار دوباره هستیم",
            font_scale="large",
        )
        stress_image = ReceiptRenderer(paths.get_asset_dir() / "fonts", "large").render(stress)
        stress_image.convert("RGB").save(str(OUT_DIR / "09-receipt-stress-large.png"))
        print("saved: 09-receipt-stress-large.png")

    steps = [
        (lambda: at_resolution(RESOLUTIONS[0], "01-order-1920.png"), 60),
        (lambda: at_resolution(RESOLUTIONS[1], "01-order-1366.png"), 60),
        (lambda: at_resolution(RESOLUTIONS[2], "01-order-1024.png"), 60),
        (lambda: window.resize(*MAIN), 30),
        (lambda: page(1) or grab("02-products-1366.png"), 60),
        (lambda: page(2) or grab("03-history-1366.png"), 60),
        (dialogs, 60),
        (reports_tabs, 60),
        (lambda: page(4) or grab("05-settings-1366.png"), 60),
        (order_with_toast, 60),
        (lambda: (page(0), window._order_page._search.setText("قورمه‌سبزی"), grab("01c-order-empty-search-1366.png"), window._order_page._search.setText("")), 60),
        (receipt_sample, 60),
        (app.quit, 60),
    ]
    state = {"index": 0}

    def run_step() -> None:
        if state["index"] < len(steps):
            steps[state["index"]][0]()
            state["index"] += 1
            QTimer.singleShot(steps[state["index"] - 1][1], run_step)

    window.resize(*MAIN)
    window.show()
    QTimer.singleShot(250, run_step)
    app.exec()
    context.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
