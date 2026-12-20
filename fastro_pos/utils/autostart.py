"""Run-at-Windows-logon support via the ``HKCU ...\\Run`` registry key.

The store is injectable so the logic is unit-testable on any OS; on real
Windows the real registry is used through ``winreg`` (stdlib only).
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Protocol

log = logging.getLogger(__name__)

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_VALUE_NAME = "FastROPOS"


class AutoStartError(RuntimeError):
    """Autostart requested on a platform that cannot support it."""


class _KeyValueStore(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class _WinRegStore:
    """Real registry store (Windows only)."""

    def __init__(self) -> None:
        import winreg  # noqa: F401 — import checked by caller

        self._winreg = winreg

    def get(self, name: str) -> str | None:
        try:
            with self._winreg.OpenKey(self._winreg.HKEY_CURRENT_USER, RUN_KEY_PATH) as key:
                value, _type = self._winreg.QueryValueEx(key, name)
                return str(value)
        except FileNotFoundError:
            return None

    def set(self, name: str, value: str) -> None:
        with self._winreg.CreateKey(self._winreg.HKEY_CURRENT_USER, RUN_KEY_PATH) as key:
            self._winreg.SetValueEx(key, name, 0, self._winreg.REG_SZ, value)

    def delete(self, name: str) -> None:
        try:
            with self._winreg.OpenKey(
                self._winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, self._winreg.KEY_SET_VALUE
            ) as key:
                self._winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


def _exe_command() -> str:
    """Command line that relaunches the app (works frozen and from source)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    main_script = Path(sys.argv[0]).resolve()
    return f'"{sys.executable}" "{main_script}"'


class AutoStartManager:
    """Enable/disable launching the app when the user logs into Windows."""

    def __init__(self, store: _KeyValueStore | None = None) -> None:
        self._injected = store

    def _store(self) -> _KeyValueStore:
        if self._injected is not None:
            return self._injected
        if sys.platform != "win32":
            raise AutoStartError("اجرای خودکار فقط روی ویندوز پشتیبانی می‌شود.")
        return _WinRegStore()

    def available(self) -> bool:
        return self._injected is not None or sys.platform == "win32"

    def enable(self) -> None:
        self._store().set(APP_VALUE_NAME, _exe_command())
        log.info("Autostart enabled: %s", _exe_command())

    def disable(self) -> None:
        self._store().delete(APP_VALUE_NAME)
        log.info("Autostart disabled")

    def is_enabled(self) -> bool:
        return self._store().get(APP_VALUE_NAME) is not None
