"""Generate real UI screenshots + a rendered receipt sample (for docs).

Usage: python scripts/screenshot.py [output_dir]
Runs the actual app offscreen with demo data, drives the real pages and
saves PNGs. Nothing here is mocked — it is the live application UI.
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

from fastro_pos.context import AppContext
from fastro_pos.demo_seed import seed_demo
from fastro_pos.ui.main_window import MainWindow
from fastro_pos.ui.theme import apply_theme
from fastro_pos.config import paths

OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/home/z/my-project/download/screenshots")
DATA_DIR = Path("/tmp/fastro-demo-data")

PAGES = {
    0: "01-order-view.png",
    1: "02-products.png",
    2: "03-history.png",
    3: "04-reports.png",
    4: "05-settings.png",
}


def main() -> int:
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv)
    apply_theme(app, paths.get_asset_dir())

    context = AppContext.create(data_dir=DATA_DIR)
    seed_demo(context)
    # silent printing to a file so auto-print after placing demo orders works
    context.settings.set("printer_name", f"file:{DATA_DIR / 'print.bin'}")

    # two real orders (one later voided) so history/reports show live data
    from fastro_pos.models.order import CartItem

    products = context.products.list_products()
    if len(products) >= 4:
        context.orders.place_order(
            [CartItem(int(products[0].id), 2), CartItem(int(products[3].id), 1)]
        )
        second = context.orders.place_order([CartItem(int(products[1].id), 1)])
        context.orders.void_order(int(second.id))

    window = MainWindow(context)
    window.resize(1280, 800)
    window.show()

    state = {"index": 0}

    def grab_next() -> None:
        index = state["index"]
        if index in PAGES:
            window._nav.setCurrentRow(index)
            app.processEvents()
            window.grab().save(str(OUT_DIR / PAGES[index]))
        state["index"] += 1
        if state["index"] in PAGES:
            QTimer.singleShot(60, grab_next)
        else:
            QTimer.singleShot(60, render_receipt_sample)
            QTimer.singleShot(120, app.quit)

    def render_receipt_sample() -> None:
        from fastro_pos.printing.receipt_renderer import ReceiptRenderer

        orders = context.orders.search_orders()
        if orders:
            data = context.printing.build_receipt_data(orders[-1])
            image = ReceiptRenderer(paths.get_asset_dir() / "fonts", data.font_scale).render(data)
            image.convert("RGB").save(str(OUT_DIR / "06-receipt-sample.png"))

    QTimer.singleShot(250, grab_next)
    app.exec()
    context.close()
    print("saved:", ", ".join(p.name for p in sorted(OUT_DIR.glob("*.png"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
