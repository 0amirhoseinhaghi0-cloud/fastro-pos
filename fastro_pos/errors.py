"""Central exception hierarchy.

All messages are in Persian and safe to show to the operator directly.
Every user-facing error inherits from :class:`FastroError` so the UI can
catch one base class and unexpected bugs still surface as real tracebacks.
"""
from __future__ import annotations


class FastroError(Exception):
    """Base class for all expected, user-presentable application errors."""


class ValidationError(FastroError):
    """Invalid input data (empty cart, bad price, bad date, ...)."""


class NotFoundError(FastroError):
    """Requested record does not exist."""


class CategoryInUseError(FastroError):
    """A category cannot be deleted because products still reference it."""

    def __init__(self, message: str, product_count: int = 0) -> None:
        super().__init__(message)
        self.product_count = product_count


class DatabaseError(FastroError):
    """SQLite failure after translation to a Persian, safe message."""


class PrinterError(FastroError):
    """Printing failed for any reason; the order itself stays untouched."""


class PrinterNotConfiguredError(PrinterError):
    """No printer selected in settings."""


class PrinterUnavailableError(PrinterError):
    """Printer/driver cannot be reached (off, unplugged, missing)."""


class BackupError(FastroError):
    """Backup creation or pruning failed."""


class RestoreError(BackupError):
    """A backup file was rejected or the restore operation failed."""
