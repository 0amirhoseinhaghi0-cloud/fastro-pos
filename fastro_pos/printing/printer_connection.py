"""Printer connections: Windows spooler (RAW passthrough) + file sink.

Real target: Axiom Electronic RP80250US on USB, driven through the Windows
print spooler with datatype ``RAW`` — the ESC/POS byte stream goes to the
device untouched. Implemented with ``ctypes`` against ``winspool.drv`` so
the app needs no third-party dependency. The ``file:`` sink exists for
testing/development without hardware.

All winspool entry points get explicit ``argtypes``/``restype`` (correct
pointer/HANDLE sizing on 64-bit Windows). Every call's result is checked;
on any intermediate failure the spooler resources are released in the
proper order (EndPagePrinter → EndDocPrinter → ClosePrinter) before the
error is raised, so no job or handle is ever left dangling.
"""
from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path
from typing import Protocol

from ..errors import (
    PrinterError,
    PrinterNotConfiguredError,
    PrinterUnavailableError,
)

log = logging.getLogger(__name__)

_PRINTER_ENUM_LOCAL = 0x2
_PRINTER_ENUM_CONNECTIONS = 0x4

_BOOL = ctypes.c_int          # BOOL (WINAPI return)
_DWORD = ctypes.c_ulong
_HANDLE = ctypes.c_void_p     # HANDLE — pointer-sized, safe on x64

# Minimal CPython builds may lack ctypes.get_last_error; with use_errno=True
# on the DLL, ctypes.get_errno mirrors the same value in that case.
if hasattr(ctypes, "get_last_error"):
    _get_last_error = ctypes.get_last_error
else:  # pragma: no cover — depends on the Python build
    _get_last_error = ctypes.get_errno


class DOC_INFO_1W(ctypes.Structure):
    """DOC_INFO_1W: document name, output file, datatype."""

    _fields_ = [
        ("pDocName", ctypes.c_wchar_p),
        ("pOutputFile", ctypes.c_wchar_p),
        ("pDatatype", ctypes.c_wchar_p),
    ]


class PRINTER_INFO_4W(ctypes.Structure):
    """PRINTER_INFO_4W for EnumPrintersW: name, server, attributes."""

    _fields_ = [
        ("pPrinterName", ctypes.c_wchar_p),
        ("pServerName", ctypes.c_wchar_p),
        ("Attributes", _DWORD),
    ]


# -- winspool.drv prototypes (defined only on Windows; None elsewhere) --------
if sys.platform == "win32":
    _winspool = ctypes.WinDLL("winspool.drv", use_last_error=True, use_errno=True)

    _winspool.OpenPrinterW.argtypes = (ctypes.c_wchar_p, ctypes.POINTER(_HANDLE), ctypes.c_void_p)
    _winspool.OpenPrinterW.restype = _BOOL

    _winspool.StartDocPrinterW.argtypes = (_HANDLE, _DWORD, ctypes.POINTER(DOC_INFO_1W))
    _winspool.StartDocPrinterW.restype = _DWORD  # job id — 0 means failure

    # NOTE: functions that take no strings (StartPagePrinter, EndPagePrinter,
    # WritePrinter, EndDocPrinter, ClosePrinter) have NO W/A variants in
    # winspool.drv — binding them with a W suffix raises AttributeError at
    # import time. Only string-taking functions (OpenPrinter, StartDocPrinter,
    # EnumPrinters, ...) have real W exports.
    _winspool.StartPagePrinter.argtypes = (_HANDLE,)
    _winspool.StartPagePrinter.restype = _BOOL

    _winspool.WritePrinter.argtypes = (_HANDLE, ctypes.c_void_p, _DWORD, ctypes.POINTER(_DWORD))
    _winspool.WritePrinter.restype = _BOOL

    _winspool.EndPagePrinter.argtypes = (_HANDLE,)
    _winspool.EndPagePrinter.restype = _BOOL

    _winspool.EndDocPrinter.argtypes = (_HANDLE,)
    _winspool.EndDocPrinter.restype = _BOOL

    _winspool.ClosePrinter.argtypes = (_HANDLE,)
    _winspool.ClosePrinter.restype = _BOOL

    _winspool.EnumPrintersW.argtypes = (
        _DWORD, ctypes.c_wchar_p, _DWORD, ctypes.c_void_p, _DWORD,
        ctypes.POINTER(_DWORD), ctypes.POINTER(_DWORD),
    )
    _winspool.EnumPrintersW.restype = _BOOL
else:
    _winspool = None  # tests substitute a fake here


class PrinterConnection(Protocol):
    def send(self, data: bytes) -> None: ...


class FilePrinterConnection:
    """Dev/test sink: writes the exact byte stream to a local file."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def send(self, data: bytes) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._path, "wb") as handle:
                handle.write(data)
        except OSError as exc:
            raise PrinterError(f"نوشتن فایل چاپ ناموفق بود: {exc}") from exc
        log.info("Print stream written to %s (%d bytes)", self._path, len(data))


class WindowsSpoolerConnection:
    """Sends raw ESC/POS bytes to a Windows printer via the spooler (RAW)."""

    def __init__(self, printer_name: str) -> None:
        self._name = printer_name

    def send(self, data: bytes) -> None:
        winspool = _winspool
        if winspool is None:  # non-Windows without a test fake
            raise PrinterUnavailableError(
                "چاپگر ویندوزی فقط روی سیستم‌عامل ویندوز قابل استفاده است."
            )

        handle = _HANDLE()
        if not winspool.OpenPrinterW(
            ctypes.c_wchar_p(self._name), ctypes.byref(handle), None
        ):
            raise PrinterUnavailableError(
                f"چاپگر «{self._name}» یافت نشد یا در دسترس نیست "
                f"(کد خطای ویندوز {_get_last_error()})."
            )

        doc_info = DOC_INFO_1W(
            ctypes.c_wchar_p("FastRO POS — فاکتور"), None, ctypes.c_wchar_p("RAW")
        )
        doc_started = False
        page_started = False
        try:
            if winspool.StartDocPrinterW(handle, 1, ctypes.byref(doc_info)) == 0:
                raise PrinterError(
                    f"شروع کار چاپ در ویندوز ناموفق بود (کد خطای ویندوز {_get_last_error()})."
                )
            doc_started = True
            if not winspool.StartPagePrinter(handle):
                raise PrinterError(
                    f"آماده‌سازی صفحه چاپ ناموفق بود (کد خطای ویندوز {_get_last_error()})."
                )
            page_started = True

            buffer = ctypes.create_string_buffer(data, len(data))
            written = _DWORD()
            if not winspool.WritePrinter(handle, buffer, len(data), ctypes.byref(written)):
                raise PrinterError(
                    f"ارسال داده به چاپگر ناموفق بود (کد خطای ویندوز {_get_last_error()})."
                )
            if written.value != len(data):
                raise PrinterError(
                    f"ارسال کامل داده به چاپگر انجام نشد "
                    f"({written.value} از {len(data)} بایت نوشته شد)."
                )
            log.info("Sent %d bytes to printer %s", len(data), self._name)
        finally:
            # Release spooler resources in the mandatory order — best effort,
            # never masks the original error raised in the try block.
            if page_started and not winspool.EndPagePrinter(handle):
                log.warning("EndPagePrinter failed (win error %s)", _get_last_error())
            if doc_started and not winspool.EndDocPrinter(handle):
                log.warning("EndDocPrinter failed (win error %s)", _get_last_error())
            if not winspool.ClosePrinter(handle):
                log.warning("ClosePrinter failed (win error %s)", _get_last_error())


def list_windows_printers() -> list[str]:
    """Installed printer names (Windows only; empty list elsewhere)."""
    if _winspool is None:
        return []
    winspool = _winspool
    flags = _PRINTER_ENUM_LOCAL | _PRINTER_ENUM_CONNECTIONS
    needed = _DWORD()
    count = _DWORD()
    winspool.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(needed), ctypes.byref(count))
    if needed.value == 0:
        return []
    buffer = ctypes.create_string_buffer(needed.value)
    if not winspool.EnumPrintersW(
        flags, None, 4, buffer, needed.value, ctypes.byref(needed), ctypes.byref(count)
    ):
        return []
    items = ctypes.cast(buffer, ctypes.POINTER(PRINTER_INFO_4W))
    return [items[i].pPrinterName for i in range(count.value)]


def create_connection(printer_name: str) -> PrinterConnection:
    """Factory: ``file:<path>`` → file sink, otherwise Windows spooler."""
    name = (printer_name or "").strip()
    if not name:
        raise PrinterNotConfiguredError(
            "چاپگر انتخاب نشده است؛ ابتدا از صفحه تنظیمات چاپگر را انتخاب کنید."
        )
    if name.startswith("file:"):
        return FilePrinterConnection(Path(name[5:].strip()))
    if sys.platform == "win32":
        return WindowsSpoolerConnection(name)
    raise PrinterUnavailableError(
        "چاپگر ویندوزی فقط روی سیستم‌عامل ویندوز قابل استفاده است."
    )
