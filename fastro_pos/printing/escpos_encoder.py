"""ESC/POS raster encoder (Axiom RP80250US and compatible 80 mm printers).

Byte layout produced:
    ESC @            initialize
    GS v 0 m xL xH yL yH <raster data>    print bit image (m=0, 203 dpi)
    GS V 66 0        partial paper cut

``x`` is bytes-per-line (576 dots / 8 = 72) and ``y`` is the height in dots;
PIL mode ``'1'`` packs pixels MSB-first exactly as ESC/POS expects.

Polarity: PIL mode ``'1'`` stores *black* as 0, but the GS v 0 raster
command prints a dot wherever the bit is SET (1). The stream therefore
carries the INVERSE of the rendered image — dark text becomes set bits
and the untouched paper stays white. Getting this backwards prints a
solid black receipt with white text (exactly the defect seen on the
RP80250US), so the bits are swapped here before packing.
"""
from __future__ import annotations

import struct

from PIL import Image

from ..config import constants as c

ESC_INIT = b"\x1b\x40"
GS_RASTER = b"\x1d\x76\x30"
CUT_PARTIAL = b"\x1d\x56\x42\x00"  # GS V m=66 n=0 → partial cut


def image_to_escpos_bytes(image: Image.Image) -> bytes:
    # ESC/POS GS v 0 prints a dot wherever the raster bit is SET, while PIL
    # stores ink as pixel value 0. Binarize with a hard threshold (no
    # dithering — small Persian text must stay crisp on the thermal head)
    # and swap polarity in one lookup: dark ink → 255 → set bit → printed;
    # paper → 0 → bit clear → stays white. Works for any input mode.
    gray = image.convert("L")
    image = gray.point(lambda p: 255 if p < 170 else 0, mode="1")
    width, height = image.size
    if width != c.PRINT_WIDTH_DOTS:
        raise ValueError(f"receipt width must be {c.PRINT_WIDTH_DOTS} dots, got {width}")
    bytes_per_line = width // 8
    payload = image.tobytes()
    if len(payload) != bytes_per_line * height:
        raise ValueError("unexpected raster payload size")
    header = GS_RASTER + bytes([0]) + struct.pack("<HH", bytes_per_line, height)
    return ESC_INIT + header + payload + CUT_PARTIAL
