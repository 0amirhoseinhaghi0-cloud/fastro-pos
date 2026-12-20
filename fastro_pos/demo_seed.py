"""Optional demo data for screenshots/dev testing — never used in production.

Run with:  python main.py --seed-demo
"""
from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image, ImageDraw

from .config import constants as c
from .errors import FastroError
from .printing.fonts import load_font
from .services.settings_service import KEY_PRINTER_NAME

log = logging.getLogger(__name__)

_DEMO_PRODUCTS = (
    # (name, price, category name, tile color)
    ("همبرگر مخصوص", 350_000, "ساندویچ‌ها", "#E23744"),
    ("چیزبرگر", 300_000, "ساندویچ‌ها", "#C77700"),
    ("همبرگر دوبل", 480_000, "ساندویچ‌ها", "#8B4C2B"),
    ("پیتزا پپرونی", 620_000, "پیتزاها", "#D64545"),
    ("پیتزا مخصوص", 700_000, "پیتزاها", "#7A3E9D"),
    ("پیتزا مخلوط", 650_000, "پیتزاها", "#2C7BE5"),
    ("نوشابه خانواده", 80_000, "نوشیدنی", "#1D6FA5"),
    ("آب معدنی", 30_000, "نوشیدنی", "#1D9E62"),
    ("آبمیوه پرتقال", 180_000, "نوشیدنی", "#E7A100"),
    ("نوشیدنی موهیتو", 220_000, "نوشیدنی", "#2BA57C"),
    ("مرغ بریان کامل", 890_000, "مرغ بریان", "#B97A28"),
    ("نیم مرغ با پیک نیک", 640_000, "مرغ بریان", "#9C5A1C"),
)


def _make_tile(text: str, color: str, dest: Path) -> None:
    img = Image.new("RGB", (320, 240), color)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, 309, 229], radius=18, outline=(255, 255, 255), width=4)
    font = load_font(Path(__file__).parent / "assets" / "fonts", 64, bold=True)
    draw.text((160, 110), text, font=font, fill=(255, 255, 255), anchor="mm")
    img.save(dest, format="PNG")


def seed_demo(context) -> None:
    """Create sample categories/products/orders so the UI can be explored."""
    categories = {cat.name: cat.id for cat in context.categories.list_categories()}
    fonts_dir = Path(__file__).parent / "assets" / "fonts"

    product_ids = []
    for name, price, category_name, color in _DEMO_PRODUCTS:
        image_name = f"demo_{abs(hash(name)) % 10**8}.png"
        image_path = context.images_dir / image_name
        _make_tile(name[:2], color, image_path)
        try:
            product = context.products.save_product(
                name=name,
                price=price,
                category_id=categories[category_name],
                image_source=image_path,
            )
        except FastroError as exc:
            log.warning("demo seed skipped %s: %s", name, exc)
            continue
        product_ids.append(product.id)

    # a couple of historical orders, printed to a file sink
    from .models.order import CartItem

    context.settings.set(KEY_PRINTER_NAME, f"file:{context.data_dir / 'demo_receipt.bin'}")
    if len(product_ids) >= 3:
        context.orders.place_order([CartItem(product_ids[0], 2), CartItem(product_ids[3], 1)])
        context.orders.place_order([CartItem(product_ids[1], 1)])
    log.info("demo data seeded: %d products", len(product_ids))
