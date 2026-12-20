from __future__ import annotations

from ..database.connection import Database

__all__ = ["SettingsRepository"]


class SettingsRepository:
    """Key/value store for application settings (lives inside the DB so a
    backup automatically includes the configuration)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, key: str, default: str | None = None) -> str | None:
        row = self._db.query_one("SELECT value FROM app_settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        self._db.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )

    def set_many(self, values: dict[str, str]) -> None:
        with self._db.transaction() as cur:
            for key, value in values.items():
                cur.execute(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?)"
                    " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, str(value)),
                )

    def all(self) -> dict[str, str]:
        rows = self._db.query_all("SELECT key, value FROM app_settings")
        return {r["key"]: r["value"] for r in rows}
