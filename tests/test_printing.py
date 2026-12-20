"""Printing: Persian shaping, receipt image, ESC/POS bytes, connections."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

from fastro_pos.config import constants as c
from fastro_pos.errors import PrinterNotConfiguredError, PrinterUnavailableError
from fastro_pos.models.order import CartItem
from fastro_pos.printing.escpos_encoder import (
    CUT_PARTIAL,
    ESC_INIT,
    GS_RASTER,
    image_to_escpos_bytes,
)
from fastro_pos.printing.printer_connection import create_connection
from fastro_pos.printing.receipt_data import ReceiptData, ReceiptItem
from fastro_pos.printing.receipt_renderer import ReceiptRenderer
from fastro_pos.printing.shaping import shape
from PIL import Image

FONTS_DIR = Path(__file__).resolve().parent.parent / "fastro_pos" / "assets" / "fonts"


def _sample_data(long_name: str | None = None) -> ReceiptData:
    items = [
        ReceiptItem(name="همبرگر مخصوص", quantity=2, unit_price=350_000, line_total=700_000),
        ReceiptItem(name="نوشابه خانواده", quantity=3, unit_price=80_000, line_total=240_000),
    ]
    if long_name:
        items.append(ReceiptItem(name=long_name, quantity=1, unit_price=100_000, line_total=100_000))
    return ReceiptData(
        restaurant_name="فست‌فود آریا",
        order_number="۰۰۱۲",
        date_display="۱۴۰۴/۱۰/۲۹",
        time_display="۱۴:۳۰",
        items=items,
        items_count=6 if not long_name else 7,
        total_amount=940_000 if not long_name else 1_040_000,
        footer_message="با تشکر از انتخاب شما",
        font_scale="normal",
    )


def _ink_ratio(image: Image.Image) -> float:
    gray = image.convert("L")
    histogram = gray.histogram()
    return 1 - histogram[255] / sum(histogram)


def test_shape_produces_presentation_forms():
    raw = "فست‌فود"
    shaped = shape(raw)
    assert shaped != raw
    assert len(shaped) > 0
    # presentation-form block glyphs must be present
    assert any(0xFB50 <= ord(ch) <= 0xFEFF for ch in shaped)
    assert shape("250,000") == "250,000"  # digits untouched


def test_render_image_dimensions_and_ink():
    renderer = ReceiptRenderer(FONTS_DIR, "normal")
    image = renderer.render(_sample_data())
    assert image.size[0] == c.PRINT_WIDTH_DOTS
    assert image.mode == "1"
    assert image.size[1] > 150
    assert _ink_ratio(image) > 0.01  # not blank
    assert _ink_ratio(image) < 0.95  # not full black


def test_render_works_on_fallback_engine(monkeypatch):
    """Without Raqm the reshaper+bidi path must still produce a valid image."""
    from fastro_pos.printing import shaping

    monkeypatch.setattr(shaping, "HAS_RAQM", False)
    image = ReceiptRenderer(FONTS_DIR, "normal").render(_sample_data())
    assert image.size[0] == c.PRINT_WIDTH_DOTS
    assert image.size[1] > 150
    assert _ink_ratio(image) > 0.01


def test_long_product_name_wraps_without_overflow():
    renderer = ReceiptRenderer(FONTS_DIR, "normal")
    short = renderer.render(_sample_data())
    long_name = "ساندویچ ویژه مخصوص دو لایه با پنیر چedar و قارچ و سس مخصوص خانه"
    long_render = renderer.render(_sample_data(long_name))
    assert long_render.size[0] == c.PRINT_WIDTH_DOTS
    assert long_render.size[1] > short.size[1]  # wraps to extra rows


def test_font_scales_change_height():
    normal = ReceiptRenderer(FONTS_DIR, "normal").render(_sample_data())
    large = ReceiptRenderer(FONTS_DIR, "large").render(_sample_data())
    assert large.size[1] > normal.size[1]


def test_encoder_byte_stream_structure():
    renderer = ReceiptRenderer(FONTS_DIR, "normal")
    image = renderer.render(_sample_data())
    payload = image_to_escpos_bytes(image)

    width, height = image.size
    bytes_per_line = width // 8
    expected_payload = bytes_per_line * height

    assert payload.startswith(ESC_INIT)
    assert GS_RASTER in payload
    raster_offset = payload.index(GS_RASTER)
    header = payload[raster_offset + len(GS_RASTER): raster_offset + len(GS_RASTER) + 5]
    mode = header[0]
    x, y = struct.unpack("<HH", header[1:])
    assert mode == 0
    assert x == bytes_per_line == 72
    assert y == height
    raster = payload[raster_offset + len(GS_RASTER) + 5:]
    assert len(raster) == expected_payload + len(CUT_PARTIAL)
    assert payload.endswith(CUT_PARTIAL)


def test_file_connection_round_trip(tmp_path):
    target = tmp_path / "out" / "receipt.bin"
    connection = create_connection(f"file:{target}")
    data = b"\x1b\x40hello-escpos"
    connection.send(data)
    assert target.read_bytes() == data


def test_connection_factory_errors():
    with pytest.raises(PrinterNotConfiguredError):
        create_connection("")
    if sys.platform != "win32":
        with pytest.raises(PrinterUnavailableError):
            create_connection("Some Real Printer")


def test_print_order_success_updates_status(context, tmp_path):
    product = context.products.save_product(
        name="چیزبرگر", price=300_000, category_id=int(context.categories.list_categories()[0].id)
    )
    order = context.orders.place_order([CartItem(int(product.id), 2)])
    context.settings.set("printer_name", f"file:{tmp_path / 'p.bin'}")

    from fastro_pos.models.enums import PrintStatus

    context.printing.print_order(int(order.id))
    saved = context.orders.get_order(int(order.id))
    assert saved.print_status is PrintStatus.PRINTED
    assert saved.print_attempts == 1
    stream = (tmp_path / "p.bin").read_bytes()
    assert stream.startswith(ESC_INIT) and stream.endswith(CUT_PARTIAL)


def test_failed_print_keeps_order_for_retry(context, tmp_path):
    product = context.products.save_product(
        name="برگر", price=100_000, category_id=int(context.categories.list_categories()[0].id)
    )
    order = context.orders.place_order([CartItem(int(product.id), 1)])
    # point the printer at a path whose parent is a FILE → guaranteed I/O error
    blocker = tmp_path / "blocker"
    blocker.write_text("not a dir")
    context.settings.set("printer_name", f"file:{blocker / 'out.bin'}")

    from fastro_pos.errors import PrinterError
    from fastro_pos.models.enums import PrintStatus

    with pytest.raises(PrinterError):
        context.printing.print_order(int(order.id))

    saved = context.orders.get_order(int(order.id))
    assert saved.print_status is PrintStatus.FAILED  # order kept, marked failed
    assert saved.print_attempts == 1

    # retry on a good sink → succeeds, still ONE order
    context.settings.set("printer_name", f"file:{tmp_path / 'ok.bin'}")
    context.printing.print_order(int(order.id))
    assert len(context.orders.search_orders()) == 1
    assert context.orders.get_order(int(order.id)).print_status is PrintStatus.PRINTED


def test_reprint_does_not_create_new_order(context, tmp_path):
    product = context.products.save_product(
        name="برگر", price=100_000, category_id=int(context.categories.list_categories()[0].id)
    )
    order = context.orders.place_order([CartItem(int(product.id), 1)])
    context.settings.set("printer_name", f"file:{tmp_path / 'r.bin'}")
    context.printing.print_order(int(order.id))
    context.printing.print_order(int(order.id), reprint=True)
    assert len(context.orders.search_orders()) == 1
    assert context.orders.get_order(int(order.id)).print_attempts == 2


def test_print_test_writes_stream_without_order(context, tmp_path):
    context.settings.set("printer_name", f"file:{tmp_path / 't.bin'}")
    context.printing.print_test(f"file:{tmp_path / 't.bin'}")
    assert (tmp_path / "t.bin").stat().st_size > 10
    assert len(context.orders.search_orders()) == 0


def test_extreme_prices_do_not_collide():
    """Huge unit prices at the large scale must shrink amount cells, not overlap."""
    stress = ReceiptData(
        restaurant_name="فست‌فود آریا",
        order_number="۹۹۹۹",
        date_display="۱۴۰۴/۱۰/۲۹",
        time_display="۲۳:۵۹",
        items=[
            ReceiptItem(name="ساندویچ ویژه مخصوص دو لایه با پنیر چedar قارچ و سس مخصوص خانه",
                        quantity=3, unit_price=98_500_000, line_total=295_500_000),
            ReceiptItem(name="چیزبرگر دوبل پنیر اضافه", quantity=12, unit_price=1_250_000, line_total=15_000_000),
        ],
        items_count=15,
        total_amount=310_500_000,
        footer_message="با تشکر",
        font_scale="large",
    )
    renderer = ReceiptRenderer(FONTS_DIR, "large")
    image = renderer.render(stress)
    assert image.size[0] == c.PRINT_WIDTH_DOTS
    # columns fitted: name column keeps its minimum width — no collision
    assert renderer._name_width >= ReceiptRenderer.NAME_MIN_WIDTH
    # amount columns actually widened to fit their content
    assert renderer._qty_col_width > ReceiptRenderer.QTY_COL_WIDTH
    assert renderer._total_col_width > ReceiptRenderer.TOTAL_COL_WIDTH
    # geometry invariant: everything fits inside the render width
    total = (renderer._qty_col_width + renderer._total_col_width
             + 2 * ReceiptRenderer.COL_GAP + ReceiptRenderer.NAME_MIN_WIDTH
             + 2 * ReceiptRenderer.MARGIN)
    assert total <= ReceiptRenderer.RENDER_WIDTH
    # no overlap: qty text fits inside its (widened) column at the chosen font
    from fastro_pos.printing.shaping import measure

    assert measure(renderer._f_qty, "۳ × ۹۸,۵۰۰,۰۰۰") + 12 <= renderer._qty_col_width


def test_normal_prices_keep_standard_layout():
    """Common prices keep scale 1.0; columns only widen as much as needed."""
    renderer = ReceiptRenderer(FONTS_DIR, "normal")
    renderer.render(_sample_data())
    assert renderer._amount_scale == 1.0
    assert renderer._qty_col_width >= ReceiptRenderer.QTY_COL_WIDTH
    assert renderer._total_col_width >= ReceiptRenderer.TOTAL_COL_WIDTH
    assert renderer._name_width >= ReceiptRenderer.NAME_MIN_WIDTH
