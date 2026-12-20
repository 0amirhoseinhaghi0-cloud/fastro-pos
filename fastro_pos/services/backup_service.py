from __future__ import annotations

import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Callable

from ..database.connection import Database
from ..errors import BackupError, RestoreError
from ..services.settings_service import SettingsService
from ..database.migrations import REQUIRED_TABLES

BACKUP_PREFIX = "fastro_"


class BackupService:
    """Backup/restore through SQLite's online Backup API.

    ``sqlite3.Connection.backup()`` copies a consistent snapshot of a live
    database (WAL included, mid-transaction safe) — never a raw file copy.
    Every backup file is verified (integrity_check + required tables) before
    being published and again before a restore.
    """

    def __init__(
        self,
        db: Database,
        settings: SettingsService,
        default_backup_dir: Path,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._default_backup_dir = Path(default_backup_dir)
        self._clock = clock or datetime.now

    # -- helpers -----------------------------------------------------------------

    def _now(self) -> datetime:
        return self._clock()

    def backup_dir(self) -> Path:
        configured = self._settings.backup_dir()
        target = Path(configured) if configured else self._default_backup_dir
        target.mkdir(parents=True, exist_ok=True)
        return target

    # -- create ------------------------------------------------------------------

    def create_backup(
        self,
        dest_dir: Path | str | None = None,
        label: str = "manual",
        when: datetime | None = None,
    ) -> Path:
        dest = Path(dest_dir) if dest_dir else self.backup_dir()
        dest.mkdir(parents=True, exist_ok=True)
        stamp = (when or self._now()).strftime("%Y%m%d_%H%M%S")
        final_path = dest / f"{BACKUP_PREFIX}{label}_{stamp}.db"
        tmp_path = dest / f"{BACKUP_PREFIX}{label}_{stamp}.tmp"

        try:
            snapshot = sqlite3.connect(str(tmp_path))
            try:
                self._db.connection.backup(snapshot)
            finally:
                snapshot.close()
            self.verify_backup_file(tmp_path)
            os.replace(tmp_path, final_path)
        except (sqlite3.Error, OSError, RestoreError) as exc:
            tmp_path.unlink(missing_ok=True)
            raise BackupError(f"تهیه نسخه پشتیبان ناموفق بود: {exc}") from exc

        self._prune(dest)
        return final_path

    def auto_backup_if_due(self, now: datetime | None = None) -> Path | None:
        """One automatic backup per calendar day, on first app start."""
        if not self._settings.auto_backup_enabled():
            return None
        moment = now or self._now()
        stamp = moment.strftime("%Y%m%d")
        target_dir = self.backup_dir()
        if any(target_dir.glob(f"{BACKUP_PREFIX}auto_{stamp}_*.db")):
            return None
        return self.create_backup(label="auto", when=moment)

    # -- verify -------------------------------------------------------------------

    def verify_backup_file(self, path: Path | str) -> None:
        path = Path(path)
        if not path.is_file() or path.stat().st_size == 0:
            raise RestoreError("فایل پشتیبان یافت نشد یا خالی است.")
        try:
            conn = sqlite3.connect(str(path))
            try:
                result = conn.execute("PRAGMA integrity_check").fetchall()
                if not result or any(row[0] != "ok" for row in result):
                    raise RestoreError("ساختار فایل پشتیبان آسیب‌دیده است.")
                tables = {
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
            finally:
                conn.close()
        except sqlite3.DatabaseError as exc:
            raise RestoreError("فایل انتخاب‌شده یک نسخه پشتیبان معتبر نیست.") from exc
        except RestoreError:
            raise
        missing = [t for t in REQUIRED_TABLES if t not in tables]
        if missing:
            raise RestoreError("فایل پشتیبان به پایگاه‌داده این برنامه تعلق ندارد.")

    # -- restore ---------------------------------------------------------------------

    def restore_backup(self, path: Path | str) -> None:
        path = Path(path)
        self.verify_backup_file(path)
        db_file = self._db.path
        self._db.close()  # checkpoints + closes WAL files
        try:
            for suffix in ("-wal", "-shm"):
                side = db_file.with_name(db_file.name + suffix)
                side.unlink(missing_ok=True)
            tmp_target = db_file.with_name(db_file.name + ".restore.tmp")
            shutil.copyfile(path, tmp_target)
            os.replace(tmp_target, db_file)
        except OSError as exc:
            raise RestoreError(f"بازیابی نسخه پشتیبان ناموفق بود: {exc}") from exc
        finally:
            self._db.connect()

    # -- retention ----------------------------------------------------------------------

    def _prune(self, dest: Path) -> None:
        keep = self._settings.backup_keep_count()
        backups = sorted(
            (f for f in dest.glob(f"{BACKUP_PREFIX}*.db") if f.is_file()),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        for old in backups[keep:]:
            try:
                old.unlink()
            except OSError:
                pass
