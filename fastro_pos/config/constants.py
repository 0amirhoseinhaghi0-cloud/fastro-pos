"""Application-wide constants (single source of truth)."""
from __future__ import annotations

APP_NAME = "FastRO POS"
APP_TITLE_FA = "فست‌رو پوز — سامانه صندوق فروش فست‌فود"
VERSION = "1.0.0"

# Restart loop: run_app() re-execs the process when the app exits with this code
# (used after a backup restore so the new database is loaded cleanly).
RESTART_EXIT_CODE = 77

# Default product categories created on first run (editable by the user).
DEFAULT_CATEGORIES: tuple[str, ...] = ("ساندویچ‌ها", "پیتزاها", "نوشیدنی", "مرغ بریان")

DEFAULT_RESTAURANT_NAME = "فست‌فود"
DEFAULT_RECEIPT_FOOTER = "با تشکر از انتخاب شما"

# Thermal printer profile: Axiom Electronic RP80250US, 80 mm, 250 mm/s.
PRINTER_MODEL = "Axiom Electronic RP80250US"
PAPER_WIDTH_MM = 80
PRINT_DPI = 203
PRINT_WIDTH_DOTS = 576  # 80 mm at 203 dpi

MONEY_UNIT = "ریال"

DB_FILE_NAME = "fastro.db"
PRODUCT_IMAGES_DIR_NAME = "product_images"
BACKUPS_DIR_NAME = "backups"
LOGS_DIR_NAME = "logs"

BACKUP_KEEP_DEFAULT = 10
DAILY_NUMBER_WIDTH = 4  # 0000, 0001, ...
