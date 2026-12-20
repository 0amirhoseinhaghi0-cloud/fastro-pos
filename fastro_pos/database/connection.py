"""Single shared SQLite connection tuned for durability on power loss.

Settings and why they matter for this POS:
- ``journal_mode=WAL``        → readers never block the writer; crash-safe.
- ``synchronous=FULL``        → committed orders survive sudden power off
  (the write is flushed to disk, not only to the OS cache).
- ``foreign_keys=ON``         → referential integrity enforced per connection.
- ``busy_timeout``            → no spurious "database is locked" errors.
- ``isolation_level=None``    → explicit transaction control (BEGIN IMMEDIATE).

A single connection guarded by an :class:`RLock` keeps the desktop app simple
and correct; long-running workers talk to the UI thread through callbacks
instead of owning their own connections.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ..errors import DatabaseError


class Database:
    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self._in_txn = False
        self.connect()

    # -- lifecycle ----------------------------------------------------------

    def connect(self) -> None:
        with self._lock:
            if self._conn is not None:
                return
            try:
                conn = sqlite3.connect(
                    self._path,
                    isolation_level=None,
                    check_same_thread=False,
                    timeout=10,
                )
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=FULL")
                conn.execute("PRAGMA busy_timeout=10000")
            except sqlite3.Error as exc:
                raise DatabaseError(f"اتصال به دیتابیس ممکن نشد: {exc}") from exc
            self._conn = conn

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass  # best-effort checkpoint before closing
                self._conn.close()
                self._conn = None

    @property
    def path(self) -> Path:
        return self._path

    @property
    def connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise DatabaseError("دیتابیس بسته است.")
        return self._conn

    # -- querying ------------------------------------------------------------

    def execute(self, sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
        """Run a single statement in autocommit mode (with the lock held)."""
        with self._lock:
            try:
                return self.connection.execute(sql, params)
            except sqlite3.Error as exc:
                raise DatabaseError(f"خطای دیتابیس: {exc}") from exc

    def query_all(self, sql: str, params: tuple | list = ()) -> list[sqlite3.Row]:
        with self._lock:
            try:
                return self.connection.execute(sql, params).fetchall()
            except sqlite3.Error as exc:
                raise DatabaseError(f"خطای دیتابیس: {exc}") from exc

    def query_one(self, sql: str, params: tuple | list = ()) -> sqlite3.Row | None:
        with self._lock:
            try:
                return self.connection.execute(sql, params).fetchone()
            except sqlite3.Error as exc:
                raise DatabaseError(f"خطای دیتابیس: {exc}") from exc

    # -- transactions ----------------------------------------------------------

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Cursor]:
        """``BEGIN IMMEDIATE`` transaction; commits on success, rolls back on
        any exception. Not nestable — repositories are designed so only one
        layer opens the transaction per operation."""
        with self._lock:
            if self._in_txn:
                raise DatabaseError("تراکنش تو در تو مجاز نیست.")
            cur = self.connection.cursor()
            self._in_txn = True
            try:
                cur.execute("BEGIN IMMEDIATE")
                yield cur
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise
            finally:
                self._in_txn = False
                cur.close()
