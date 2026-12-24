"""Application entry point: Qt app bootstrap, demo seeding, restart loop."""
from __future__ import annotations

import logging
import os
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from .config import constants as c
from .config import paths
from .context import AppContext
from .errors import BackupError, DatabaseError
from .ui.icons import app_icon
from .ui.main_window import MainWindow
from .ui.theme import apply_theme
from .utils.logging_setup import setup_logging

log = logging.getLogger(__name__)


def run_app(seed_demo: bool = False) -> int:
    setup_logging(paths.get_logs_dir())
    log.info("Starting %s %s", c.APP_NAME, c.VERSION)

    app = QApplication(sys.argv)
    app.setApplicationName(c.APP_NAME)
    # Brand mark for the title bar / taskbar — previously unset, so Windows
    # showed a generic default icon next to the app name (reported unclear).
    app.setWindowIcon(app_icon())
    apply_theme(app, paths.get_asset_dir())

    try:
        context = AppContext.create()
    except DatabaseError as exc:
        QMessageBox.critical(None, "خطای دیتابیس", str(exc))
        return 1

    if seed_demo:
        from .demo_seed import seed_demo

        seed_demo(context)

    try:
        context.backup.auto_backup_if_due()
    except BackupError as exc:
        log.warning("auto backup failed: %s", exc)

    window = MainWindow(context)
    window.showMaximized()
    log.info("UI ready")

    code = app.exec()
    context.close()
    if code == c.RESTART_EXIT_CODE:
        log.info("restart requested (post-restore)")
        _restart_process()
    return code


def _restart_process() -> None:  # pragma: no cover - process-level action
    if getattr(sys, "frozen", False):
        os.execv(sys.executable, [sys.executable])
    os.execv(sys.executable, [sys.executable, *sys.argv])
