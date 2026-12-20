"""Filesystem layout: data dir (LocalAppData), assets, db, images, logs.

User data NEVER lives in the install directory — it goes to
``%LOCALAPPDATA%\\FastROPOS`` on Windows so upgrades/reinstalls never
delete the database, product images or backups. Override with the
``FASTROPOS_DATA_DIR`` environment variable (used by the test suite).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import constants as c


def get_data_dir() -> Path:
    override = os.environ.get("FASTROPOS_DATA_DIR")
    if override:
        data_dir = Path(override)
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        data_dir = Path(base) / "FastROPOS"
    else:
        data_dir = Path.home() / ".local" / "share" / "FastROPOS"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_asset_dir() -> Path:
    """Bundled read-only assets (fonts, icons, images)."""
    if getattr(sys, "frozen", False):  # PyInstaller bundle
        return Path(getattr(sys, "_MEIPASS")) / "fastro_pos" / "assets"
    return Path(__file__).resolve().parent.parent / "assets"


def get_db_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / c.DB_FILE_NAME


def get_images_dir(data_dir: Path | None = None) -> Path:
    images = (data_dir or get_data_dir()) / c.PRODUCT_IMAGES_DIR_NAME
    images.mkdir(parents=True, exist_ok=True)
    return images


def get_backups_dir(data_dir: Path | None = None) -> Path:
    backups = (data_dir or get_data_dir()) / c.BACKUPS_DIR_NAME
    backups.mkdir(parents=True, exist_ok=True)
    return backups


def get_logs_dir(data_dir: Path | None = None) -> Path:
    logs = (data_dir or get_data_dir()) / c.LOGS_DIR_NAME
    logs.mkdir(parents=True, exist_ok=True)
    return logs
