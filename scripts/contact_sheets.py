"""Combine review screenshots into contact sheets (legible, few files)."""
from PIL import Image
from pathlib import Path

SRC = Path("/home/z/my-project/download/screenshots")
DST = Path("/tmp/render")
DST.mkdir(parents=True, exist_ok=True)


def sheet(names, out, cols=2, width=680):
    images = [Image.open(SRC / n).convert("RGB") for n in names]
    scaled = []
    for img in images:
        ratio = width / img.width
        scaled.append(img.resize((width, int(img.height * ratio)), Image.LANCZOS))
    rows = (len(scaled) + cols - 1) // cols
    row_heights = []
    for r in range(rows):
        row_heights.append(max(im.height for im in scaled[r * cols:(r + 1) * cols]))
    W = cols * width + (cols + 1) * 8
    H = sum(row_heights) + (rows + 1) * 8
    canvas = Image.new("RGB", (W, H), (230, 232, 236))
    y = 8
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if i < len(scaled):
                canvas.paste(scaled[i], (8 + c * (width + 8), y))
        y += row_heights[r] + 8
    canvas.save(DST / out, quality=88)
    print(out, canvas.size)


sheet(["01-order-1366.png", "02-products-1366.png",
       "03-history-1366.png", "03b-order-detail-1366.png"], "sheet1-pages.jpg")
sheet(["04a-reports-daily-1366.png", "04b-reports-monthly-1366.png",
       "04c-reports-products-1366.png", "05-settings-1366.png"], "sheet2-reports.jpg")
sheet(["07-product-dialog-1366.png", "06-category-dialog-1366.png",
       "01b-order-toast-1366.png", "01-order-1366.png"], "sheet3-dialogs.jpg")
sheet(["01-order-1920.png", "01-order-1366.png", "01-order-1024.png"], "sheet4-resolutions.jpg", cols=1, width=900)
