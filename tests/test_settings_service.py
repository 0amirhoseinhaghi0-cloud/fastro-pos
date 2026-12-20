"""Settings service: defaults, typed accessors, validation."""
from __future__ import annotations

import pytest

from fastro_pos.errors import ValidationError
from fastro_pos.services.settings_service import (
    KEY_AUTO_BACKUP,
    KEY_BACKUP_KEEP,
    KEY_PRINTER_NAME,
    SettingsService,
)


def test_defaults(context):
    settings = context.settings
    assert settings.restaurant_name()
    assert settings.receipt_font_scale() == "normal"
    assert settings.auto_backup_enabled() is True
    assert settings.backup_keep_count() >= 1


def test_set_and_get_round_trip(context):
    context.settings.set(KEY_PRINTER_NAME, "RP80250US")
    assert context.settings.printer_name() == "RP80250US"


def test_save_settings_persists_everything(context):
    context.settings.save_settings(
        restaurant_name="فست‌فود آریا",
        receipt_footer="نوش جان!",
        receipt_font_scale="large",
        receipt_font="Vazirmatn-Medium",
        printer_name="file:C:/tmp/t.bin",
        backup_dir="",
        auto_backup_enabled=False,
        backup_keep_count=7,
    )
    settings = context.settings
    assert settings.restaurant_name() == "فست‌فود آریا"
    assert settings.receipt_footer() == "نوش جان!"
    assert settings.receipt_font_scale() == "large"
    assert settings.receipt_font() == "Vazirmatn-Medium"
    assert settings.auto_backup_enabled() is False
    assert settings.backup_keep_count() == 7


def test_save_settings_validation(context):
    with pytest.raises(ValidationError):
        context.settings.save_settings(
            restaurant_name="  ",
            receipt_footer="",
            receipt_font_scale="normal",
            receipt_font="Vazirmatn",
            printer_name="",
            backup_dir="",
            auto_backup_enabled=True,
            backup_keep_count=10,
        )
    with pytest.raises(ValidationError):
        context.settings.save_settings(
            restaurant_name="فست‌فود",
            receipt_footer="",
            receipt_font_scale="giant",  # invalid scale
            receipt_font="Vazirmatn",
            printer_name="",
            backup_dir="",
            auto_backup_enabled=True,
            backup_keep_count=10,
        )
    with pytest.raises(ValidationError):
        context.settings.save_settings(
            restaurant_name="فست‌فود",
            receipt_footer="",
            receipt_font_scale="normal",
            receipt_font="ComicSans",  # unknown family
            printer_name="",
            backup_dir="",
            auto_backup_enabled=True,
            backup_keep_count=10,
        )


def test_receipt_font_falls_back_on_unknown(context):
    context.settings.set("receipt_font", "ComicSans")
    assert context.settings.receipt_font() == "Vazirmatn"


def test_backup_keep_count_falls_back_on_garbage(context):
    context.settings.set(KEY_BACKUP_KEEP, "abc")
    assert context.settings.backup_keep_count() >= 1
