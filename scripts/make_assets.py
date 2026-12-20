"""Generate bundled binary assets: app icon (.ico) and product placeholder.

Run once from the repo root:  python scripts/make_assets.py
Outputs are committed with the source so builds never depend on this script.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "fastro_pos" / "assets"

ACCENT = (226, 55, 68)      # #E23744
ACCENT_DARK = (185, 43, 54)
INK = (30, 37, 48)


def make_app_icon(dest: Path) -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, 247, 247], radius=56, fill=ACCENT)
    d.rounded_rectangle([8, 8, 247, 247], radius=56, outline=ACCENT_DARK, width=6)
    # stylised burger
    d.rounded_rectangle([56, 78, 200, 122], radius=22, fill=(255, 255, 255))   # top bun
    d.rounded_rectangle([56, 132, 200, 162], radius=14, fill=INK)              # patty
    d.rounded_rectangle([56, 172, 200, 206], radius=20, fill=(255, 255, 255))  # bottom bun
    img.save(dest, format="ICO", sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("icon:", dest)


def make_placeholder(dest: Path) -> None:
    w, h = 320, 240
    img = Image.new("RGB", (w, h), (236, 239, 244))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=18, outline=(205, 212, 222), width=3)
    d.ellipse([100, 50, 220, 170], outline=(176, 186, 200), width=8)   # plate rim
    d.ellipse([125, 75, 195, 145], fill=(255, 255, 255))               # plate
    d.line([64, 70, 64, 170], fill=(176, 186, 200), width=10)          # fork stem
    for tine in (52, 64, 76):
        d.line([tine, 50, tine, 72], fill=(176, 186, 200), width=8)
    d.line([256, 70, 256, 170], fill=(176, 186, 200), width=10)        # knife
    d.polygon([(256, 70), (242, 88), (256, 104)], fill=(176, 186, 200))
    img.save(dest, format="PNG")
    print("placeholder:", dest)


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / "images").mkdir(parents=True, exist_ok=True)
    make_app_icon(ASSETS / "app.ico")
    make_placeholder(ASSETS / "images" / "placeholder.png")
