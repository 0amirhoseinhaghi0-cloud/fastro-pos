"""Backup: create/verify/restore through the SQLite Backup API + retention."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from fastro_pos.errors import RestoreError
from fastro_pos.models.order import CartItem
from fastro_pos.services.backup_service import BACKUP_PREFIX


def test_backup_created_and_verified(context, tmp_path):
    path = context.backup.create_backup(dest_dir=tmp_path / "bk")
    assert path.is_file() and path.stat().st_size > 0
    assert path.name.startswith(f"{BACKUP_PREFIX}manual_")
    context.backup.verify_backup_file(path)  # must not raise


def test_verify_rejects_garbage(context, tmp_path):
    fake = tmp_path / "fake.db"
    fake.write_bytes(b"not a database at all")
    with pytest.raises(RestoreError):
        context.backup.verify_backup_file(fake)


def test_restore_round_trip(context, tmp_path):
    product = context.products.save_product(
        name="برگر", price=100_000, category_id=int(context.categories.list_categories()[0].id)
    )
    context.orders.place_order([CartItem(int(product.id), 1)])
    backup_file = context.backup.create_backup(dest_dir=tmp_path / "bk")

    # add data after the backup
    context.orders.place_order([CartItem(int(product.id), 2)])
    assert len(context.orders.search_orders()) == 2

    context.backup.restore_backup(backup_file)
    orders = context.orders.search_orders()
    assert len(orders) == 1  # post-backup order is gone, pre-backup order restored
    assert orders[0].total_amount == 100_000


def test_restore_rejects_corrupt_file(context, tmp_path):
    fake = tmp_path / "broken.db"
    fake.write_bytes(b"\x00\x01garbage")
    with pytest.raises(RestoreError):
        context.backup.restore_backup(fake)


def test_retention_keeps_last_n(context, tmp_path):
    context.settings.set("backup_keep_count", "3")
    for index in range(5):
        context.backup.create_backup(dest_dir=tmp_path / "bk", label=f"m{index}")
        Path(tmp_path / "bk").glob("*.db")
    files = sorted((tmp_path / "bk").glob(f"{BACKUP_PREFIX}*.db"))
    assert len(files) == 3


def test_auto_backup_once_per_day(context):
    first = context.backup.auto_backup_if_due(now=datetime(2025, 9, 1, 9, 0, 0))
    assert first is not None and "auto_20250901" in first.name
    again = context.backup.auto_backup_if_due(now=datetime(2025, 9, 1, 18, 0, 0))
    assert again is None  # already backed up today
    next_day = context.backup.auto_backup_if_due(now=datetime(2025, 9, 2, 8, 0, 0))
    assert next_day is not None and "auto_20250902" in next_day.name


def test_auto_backup_disabled(context):
    from fastro_pos.services.settings_service import KEY_AUTO_BACKUP

    context.settings.set(KEY_AUTO_BACKUP, "0")
    assert context.backup.auto_backup_if_due() is None
