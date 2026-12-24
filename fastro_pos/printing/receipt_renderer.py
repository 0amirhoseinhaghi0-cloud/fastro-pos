"""Receipt image renderer: 80 mm, RTL, fully offline.

Strategy (per project spec): never send raw Persian text to ESC/POS.
Instead render the whole receipt as a bitmap at 2x resolution with the
bundled Vazirmatn font (shaped by HarfBuzz/Raqm, falling back to
arabic_reshaper+bidi), then downscale to 576 dots (80 mm @ 203 dpi) and
convert to 1-bit. This guarantees connected letters, correct RTL order and
stable alignment on the RP80250US.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import constants as c
from ..utils.formatting import format_count, format_money
from .fonts import load_font
from .receipt_data import ReceiptData
from .shaping import draw_text, measure

_INK = (25, 25, 25)
_GRAY = (90, 90, 90)


class ReceiptRenderer:
    RENDER_WIDTH = c.PRINT_WIDTH_DOTS * 2  # 1152 px, downscaled to 576 dots
    MARGIN = 32
    # (body, bold-item, title) font sizes at 2x, per user-selected scale
    FONT_SIZES = {
        "small": (38, 42, 54),
        "normal": (44, 48, 62),
        "large": (50, 54, 70),
    }
    # RTL column geometry (at 2x): name | تعداد × فی | جمع (leftmost)
    TOTAL_COL_WIDTH = 200
    QTY_COL_WIDTH = 215
    COL_GAP = 24
    NAME_MIN_WIDTH = 320  # the name column never shrinks below this
    # amount cells shrink through this ladder when prices are extreme
    AMOUNT_SCALES = (1.0, 0.85, 0.7, 0.6, 0.5)

    def __init__(self, fonts_dir: Path, font_scale: str = "normal", font_family: str = "Vazirmatn") -> None:
        self.fonts_dir = Path(fonts_dir)
        self._family = font_family
        sizes = self.FONT_SIZES.get(font_scale, self.FONT_SIZES["normal"])
        self._f_title = load_font(self.fonts_dir, sizes[2], bold=True, family=font_family)
        self._f_body = load_font(self.fonts_dir, sizes[1], family=font_family)
        self._f_body_b = load_font(self.fonts_dir, sizes[1], bold=True, family=font_family)
        self._f_small = load_font(self.fonts_dir, sizes[0], family=font_family)
        self._line_gap = 12
        # glyph-box heights for every font used in vertical layout
        self._title_box = self._box(self._f_title)
        self._body_box = self._box(self._f_body)
        self._body_b_box = self._box(self._f_body_b)
        self._small_box = self._box(self._f_small)
        # computed per receipt in render(): dynamic column widths + the
        # scale actually used for the amount cells (1.0 in the common case)
        self._qty_col_width = self.QTY_COL_WIDTH
        self._total_col_width = self.TOTAL_COL_WIDTH
        self._amount_scale = 1.0

    # -- geometry helpers ---------------------------------------------------------

    @staticmethod
    def _box(font: ImageFont.FreeTypeFont) -> int:
        """Real glyph-box height (ascent+descent).

        Vazirmatn's box is ~1.58x the nominal size (76px @ size 48), so every
        vertical layout decision MUST use this — using ``font.size`` clips the
        bottom of white-on-black band labels and lets descenders cross the
        table borders.
        """
        ascent, descent = font.getmetrics()
        return ascent + descent

    @property
    def _name_right(self) -> int:
        return self.RENDER_WIDTH - self.MARGIN

    @property
    def _qty_right(self) -> int:
        return self.MARGIN + self._total_col_width + self.COL_GAP + self._qty_col_width

    @property
    def _total_right(self) -> int:
        return self.MARGIN + self._total_col_width

    @property
    def _name_width(self) -> int:
        """Name column: from the qty column's left edge to the right margin."""
        return self._name_right - (self._qty_right - self.COL_GAP)

    @property
    def _total_center(self) -> int:
        """Horizontal center of the leftmost جمع column box."""
        return (self.MARGIN + self._total_right) // 2

    @property
    def _qty_center(self) -> int:
        """Horizontal center of the تعداد × فی column box."""
        return ((self._total_right + self.COL_GAP) + self._qty_right) // 2

    def _fit_columns(self, data: ReceiptData) -> tuple[ImageFont.FreeTypeFont, ImageFont.FreeTypeFont]:
        """Pick amount-cell fonts/columns so money text never collides.

        Extreme prices (e.g. ۹۸,۵۰۰,۰۰۰ at the large scale) are wider than
        the fixed columns; shrink the amount font until qty+total columns
        fit while the name column keeps its minimum width.
        """
        qty_texts = [f"{format_count(i.quantity)} × {format_money(i.unit_price)}" for i in data.items]
        qty_texts.append("تعداد × فی")
        total_texts = [format_money(i.line_total) for i in data.items]
        total_texts.append(format_money(data.total_amount))

        available = self._name_right - self.MARGIN - 2 * self.COL_GAP - self.NAME_MIN_WIDTH
        for scale in self.AMOUNT_SCALES:
            size = max(20, int(self._f_body.size * scale))
            f_qty = self._f_body if scale == 1.0 else load_font(self.fonts_dir, size, family=self._family)
            f_total = self._f_body_b if scale == 1.0 else load_font(self.fonts_dir, size, bold=True, family=self._family)
            qty_w = max(measure(f_qty, t) for t in qty_texts)
            total_w = max(measure(f_total, t) for t in total_texts)
            if qty_w + total_w <= available or scale == self.AMOUNT_SCALES[-1]:
                self._qty_col_width = max(self.QTY_COL_WIDTH, math.ceil(qty_w) + 12)
                self._total_col_width = max(self.TOTAL_COL_WIDTH, math.ceil(total_w) + 12)
                self._amount_scale = scale
                self._f_qty = f_qty
                self._f_total = f_total
                self._qty_box = self._box(f_qty)
                self._total_box = self._box(f_total)
                return f_qty, f_total
        raise AssertionError("unreachable")

    # -- low-level draw helpers ------------------------------------------------------

    def _dashed(self, draw: ImageDraw.ImageDraw, y: int) -> int:
        x = self.MARGIN
        end = self.RENDER_WIDTH - self.MARGIN
        while x < end:
            x2 = min(x + 9, end)
            draw.line([(x, y), (x2, y)], fill=_GRAY, width=3)
            x += 16
        return y + 12

    def _wrap(self, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
        words = (text or "").split()
        if not words:
            return [""]
        lines: list[str] = []
        current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            if measure(font, trial) <= max_width:
                current = trial
                continue
            if current:
                lines.append(current)
            if measure(font, word) > max_width:
                chunk = ""
                for char in word:
                    if measure(font, chunk + char) <= max_width:
                        chunk += char
                    else:
                        lines.append(chunk)
                        chunk = char
                current = chunk
            else:
                current = word
        if current:
            lines.append(current)
        return lines

    # -- main entry --------------------------------------------------------------------

    def render(self, data: ReceiptData) -> Image.Image:
        width = self.RENDER_WIDTH
        margin = self.MARGIN
        img = Image.new("RGB", (width, 6000), "white")
        draw = ImageDraw.Draw(img)
        y = 40

        # 1) header — restaurant name only (no logo/phone/branch per spec)
        draw_text(draw, (width // 2, y), data.restaurant_name, self._f_title, _INK, "ma")
        y += self._title_box + 26
        y = self._dashed(draw, y)

        # 2) order info: number / jalali date / time (label right, value left)
        for label, value in (
            ("شماره سفارش:", data.order_number),
            ("تاریخ:", data.date_display),
            ("ساعت:", data.time_display),
        ):
            draw_text(draw, (width - margin, y), label, self._f_body, _INK, "ra")
            draw_text(draw, (margin, y), value, self._f_body_b, _INK, "la")
            y += self._body_box + 10
        y += 10
        y = self._dashed(draw, y)

        # 3) items grid: black header band + bordered rows (sample design)
        # columns are fitted first so extreme prices never collide
        f_qty, f_total = self._fit_columns(data)
        y += 8  # breathing room between the dashed rule and the table
        y = self._draw_table(draw, data, f_qty, f_total, y)
        y += 12
        y = self._dashed(draw, y)

        # 4) totals
        draw_text(draw, (width - margin, y), "تعداد اقلام:", self._f_body, _INK, "ra")
        draw_text(draw, (self._qty_center, y), format_count(data.items_count), f_total, _INK, "ma")
        y += self._body_box + 14
        draw_text(draw, (width - margin, y), "مبلغ نهایی:", self._f_body_b, _INK, "ra")
        draw_text(draw, (margin, y), f"{format_money(data.total_amount)} ریال", f_total, _INK, "la")
        y += self._total_box + 24
        y = self._dashed(draw, y)

        # 5) contact info (settings-driven; each line is skipped when empty)
        if data.phone:
            draw_text(draw, (width // 2, y), f"تلفن: {data.phone}", self._f_body, _INK, "ma")
            y += self._body_box + 12
        if data.address:
            for line in self._wrap(data.address, self._f_small, width - 2 * margin):
                draw_text(draw, (width // 2, y), line, self._f_small, _INK, "ma")
                y += self._small_box + 8
        y += 10
        y = self._dashed(draw, y)

        # 6) footer message — solid black + bold so it never fades on paper
        if data.footer_message:
            draw_text(draw, (width // 2, y), data.footer_message, self._f_body_b, _INK, "ma")
            y += self._body_b_box + 14

        y += 150  # bottom feed before the cut — keeps the receipt a touch taller

        # 7) crop → downscale to printer width → hard 1-bit threshold
        canvas = img.crop((0, 0, width, y))
        dots_height = max(1, round(canvas.height / 2))
        canvas = canvas.resize((c.PRINT_WIDTH_DOTS, dots_height), Image.LANCZOS)
        # no dithering: text strokes stay solid; ink stays pixel-0 (PIL
        # semantics) — the encoder swaps to printer polarity before packing
        return canvas.convert("L").point(lambda p: 0 if p < 170 else 255, mode="1")

    def _draw_table(self, draw: ImageDraw.ImageDraw, data: ReceiptData, f_qty, f_total, y: int) -> int:
        """Bordered items grid: black header band, white labels, grid rows."""
        right = self._name_right
        left = self.MARGIN
        line_w = 3
        head_h = self._body_b_box + 26

        # header band (solid ink, white text) — PIL anchors put xy on the
        # ASCENT line, so center each label by its real glyph-box height;
        # that keeps descenders (جمع/فی tails) fully inside the band
        draw.rectangle([left, y, right, y + head_h], fill=_INK)
        draw_text(draw, (right - 10, y + (head_h - self._body_b_box) // 2), "کالا", self._f_body_b, (255, 255, 255), "ra")
        draw_text(draw, (self._qty_center, y + (head_h - self._qty_box) // 2), "تعداد × فی", f_qty, (255, 255, 255), "ma")
        draw_text(draw, (self._total_center, y + (head_h - self._total_box) // 2), "جمع", f_total, (255, 255, 255), "ma")
        y += head_h
        table_top = y

        # measure rows first so the verticals can span the whole body
        line_h = self._body_box + 12
        rows = []
        for item in data.items:
            lines = self._wrap(item.name, self._f_body, self._name_width - 20)
            row_h = len(lines) * line_h + 18
            rows.append((item, lines, y, row_h))
            y += row_h
        table_bottom = y

        # vertical separators + outer bottom border
        sep_between_total_qty = self._total_right + self.COL_GAP // 2
        sep_between_qty_name = self._qty_right + self.COL_GAP // 2
        for x in (sep_between_total_qty, sep_between_qty_name):
            draw.line([(x, table_top), (x, table_bottom)], fill=_INK, width=line_w)
        draw.line([(left, table_bottom), (right, table_bottom)], fill=_INK, width=line_w)

        # horizontal row borders (below every row, above the first row)
        for _item, _lines, row_y, _row_h in rows:
            draw.line([(left, row_y), (right, row_y)], fill=_INK, width=line_w)

        # cells: name (wrapped, right) | qty (centered) | total (centered)
        # every cell centers its text by the real glyph-box height so
        # descenders (همبرگر's گ tails) never touch the row borders
        for item, lines, row_y, row_h in rows:
            for index, line in enumerate(lines):
                draw_text(draw, (right - 10, row_y + 9 + index * line_h), line, self._f_body, _INK, "ra")
            draw_text(
                draw,
                (self._qty_center, row_y + max(2, (row_h - self._qty_box) // 2)),
                f"{format_count(item.quantity)} × {format_money(item.unit_price)}",
                f_qty, _INK, "ma",
            )
            draw_text(
                draw,
                (self._total_center, row_y + max(2, (row_h - self._total_box) // 2)),
                format_money(item.line_total),
                f_total, _INK, "ma",
            )
        return y
