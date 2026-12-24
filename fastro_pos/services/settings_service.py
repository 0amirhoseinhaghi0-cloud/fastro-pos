from __future__ import annotations

from ..config import constants as c
from ..errors import ValidationError
from ..repositories.settings_repository import SettingsRepository

KEY_RESTAURANT_NAME = "restaurant_name"
KEY_CONTACT_PHONE = "contact_phone"
KEY_CONTACT_ADDRESS = "contact_address"
KEY_RECEIPT_FOOTER = "receipt_footer"
KEY_RECEIPT_FONT_SCALE = "receipt_font_scale"
KEY_RECEIPT_FONT = "receipt_font"
KEY_PRINTER_NAME = "printer_name"
KEY_BACKUP_DIR = "backup_dir"
KEY_AUTO_BACKUP = "auto_backup_enabled"
KEY_BACKUP_KEEP = "backup_keep_count"

FONT_SCALES: tuple[str, ...] = ("small", "normal", "large")
FONT_SCALE_LABELS: dict[str, str] = {"small": "کوچک", "normal": "متوسط", "large": "بزرگ"}

# Bundled receipt font families (files: <family>-Regular.ttf / <family>-Bold.ttf)
FONT_FAMILIES: tuple[str, ...] = ("Vazirmatn", "Vazirmatn-Medium")
FONT_FAMILY_LABELS: dict[str, str] = {"Vazirmatn": "وزیرمتن", "Vazirmatn-Medium": "وزیرمتن میانه"}

_DEFAULTS: dict[str, str] = {
    KEY_RESTAURANT_NAME: c.DEFAULT_RESTAURANT_NAME,
    KEY_CONTACT_PHONE: "",
    KEY_CONTACT_ADDRESS: "",
    KEY_RECEIPT_FOOTER: c.DEFAULT_RECEIPT_FOOTER,
    KEY_RECEIPT_FONT_SCALE: "normal",
    KEY_RECEIPT_FONT: "Vazirmatn",
    KEY_PRINTER_NAME: "",
    KEY_BACKUP_DIR: "",
    KEY_AUTO_BACKUP: "1",
    KEY_BACKUP_KEEP: str(c.BACKUP_KEEP_DEFAULT),
}


class SettingsService:
    """Typed accessor over the key/value settings table."""

    def __init__(self, repo: SettingsRepository) -> None:
        self._repo = repo

    # -- generic -------------------------------------------------------------

    def get(self, key: str) -> str:
        return self._repo.get(key, _DEFAULTS.get(key, "")) or ""

    def set(self, key: str, value: str) -> None:
        self._repo.set(key, str(value))

    # -- typed accessors -------------------------------------------------------

    def restaurant_name(self) -> str:
        return self.get(KEY_RESTAURANT_NAME) or c.DEFAULT_RESTAURANT_NAME

    def contact_phone(self) -> str:
        return self.get(KEY_CONTACT_PHONE).strip()

    def contact_address(self) -> str:
        return self.get(KEY_CONTACT_ADDRESS).strip()

    def receipt_footer(self) -> str:
        return self.get(KEY_RECEIPT_FOOTER)

    def receipt_font_scale(self) -> str:
        value = self.get(KEY_RECEIPT_FONT_SCALE)
        return value if value in FONT_SCALES else "normal"

    def receipt_font(self) -> str:
        value = self.get(KEY_RECEIPT_FONT)
        return value if value in FONT_FAMILIES else "Vazirmatn"

    def printer_name(self) -> str:
        return self.get(KEY_PRINTER_NAME).strip()

    def backup_dir(self) -> str:
        return self.get(KEY_BACKUP_DIR).strip()

    def auto_backup_enabled(self) -> bool:
        return self.get(KEY_AUTO_BACKUP) == "1"

    def backup_keep_count(self) -> int:
        try:
            return max(1, int(self.get(KEY_BACKUP_KEEP)))
        except (TypeError, ValueError):
            return c.BACKUP_KEEP_DEFAULT

    # -- bulk save (settings page) ----------------------------------------------

    def save_settings(
        self,
        *,
        restaurant_name: str,
        receipt_footer: str,
        receipt_font_scale: str,
        receipt_font: str,
        printer_name: str,
        backup_dir: str,
        auto_backup_enabled: bool,
        backup_keep_count: int,
        contact_phone: str = "",
        contact_address: str = "",
    ) -> None:
        if not (restaurant_name or "").strip():
            raise ValidationError("نام فست‌فود نمی‌تواند خالی باشد.")
        if receipt_font_scale not in FONT_SCALES:
            raise ValidationError("اندازه نوشته فاکتور نامعتبر است.")
        if receipt_font not in FONT_FAMILIES:
            raise ValidationError("فونت فاکتور نامعتبر است.")
        keep = int(backup_keep_count)
        if keep < 1:
            raise ValidationError("تعداد نسخه‌های نگهداری‌شده باید حداقل ۱ باشد.")
        self._repo.set_many(
            {
                KEY_RESTAURANT_NAME: restaurant_name.strip(),
                KEY_CONTACT_PHONE: (contact_phone or "").strip(),
                KEY_CONTACT_ADDRESS: (contact_address or "").strip(),
                KEY_RECEIPT_FOOTER: receipt_footer.strip(),
                KEY_RECEIPT_FONT_SCALE: receipt_font_scale,
                KEY_RECEIPT_FONT: receipt_font,
                KEY_PRINTER_NAME: printer_name.strip(),
                KEY_BACKUP_DIR: backup_dir.strip(),
                KEY_AUTO_BACKUP: "1" if auto_backup_enabled else "0",
                KEY_BACKUP_KEEP: str(keep),
            }
        )
