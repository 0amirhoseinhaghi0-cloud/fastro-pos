"""Schema, migrations, constraints."""
from __future__ import annotations

import pytest

from fastro_pos.database.migrations import REQUIRED_TABLES, current_version


def test_fresh_db_has_full_schema(context):
    tables = {
        row["name"]
        for row in context.db.query_all("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert set(REQUIRED_TABLES) <= tables
    assert current_version(context.db) == 1


def test_foreign_keys_enforced(context):
    with pytest.raises(Exception, match="FOREIGN KEY"):
        context.db.execute(
            "INSERT INTO products (name, price, category_id, created_at, updated_at)"
            " VALUES ('x', 1, 999999, 'now', 'now')"
        )


def test_unique_daily_number_per_date(context):
    from fastro_pos.repositories.order_repository import NewOrderItem, OrderRepository

    repo = OrderRepository(context.db)
    items = [NewOrderItem(None, "آ", 100, 1)]
    repo.create_order(jalali_date="1404-01-01", created_at="2025-01-01 10:00:00", items=items)
    # inserting a duplicate (jalali_date, daily_number) directly must fail
    with pytest.raises(Exception, match="UNIQUE"):
        context.db.execute(
            "INSERT INTO orders (daily_number, jalali_date, created_at, total_amount, items_count)"
            " VALUES (0, '1404-01-01', '2025-01-01 10:00:00', 100, 1)"
        )


def test_check_constraints(context):
    with pytest.raises(Exception, match="CHECK"):
        context.db.execute(
            "INSERT INTO orders (daily_number, jalali_date, created_at, total_amount, items_count)"
            " VALUES (0, '1404-01-01', 'now', -5, 1)"
        )
    with pytest.raises(Exception, match="CHECK"):
        context.db.execute(
            "INSERT INTO order_items (order_id, product_name, unit_price, quantity, line_total)"
            " VALUES (1, 'x', 100, 0, 100)"
        )


def test_migration_runner_is_idempotent(context):
    from fastro_pos.database.migrations import run_migrations

    assert run_migrations(context.db) == 1
    assert run_migrations(context.db) == 1
