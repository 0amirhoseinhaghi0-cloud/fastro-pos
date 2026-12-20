"""Daily order numbering: start at 0000, sequential, reset per Jalali day,
duplicate-proof after restarts or clock changes."""
from __future__ import annotations

from fastro_pos.repositories.order_repository import NewOrderItem, OrderRepository


def _items():
    return [NewOrderItem(None, "برگر", 100_000, 1)]


def test_first_order_number_is_zero(context):
    repo = OrderRepository(context.db)
    order = repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    assert order.daily_number == 0
    assert order.daily_number_str == "0000"


def test_sequential_within_day(context):
    repo = OrderRepository(context.db)
    numbers = [
        repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items()).daily_number
        for _ in range(5)
    ]
    assert numbers == [0, 1, 2, 3, 4]
    found = repo.search(date_from="1404-05-01")
    assert [o.daily_number_str for o in found] == ["0004", "0003", "0002", "0001", "0000"]  # newest first


def test_reset_on_new_jalali_day(context):
    repo = OrderRepository(context.db)
    repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    new_day = repo.create_order(jalali_date="1404-05-02", created_at="x", items=_items())
    assert new_day.daily_number == 0


def test_survives_repository_restart(context):
    repo1 = OrderRepository(context.db)
    repo1.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    repo1.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    repo2 = OrderRepository(context.db)  # simulates app restart
    third = repo2.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    assert third.daily_number == 2


def test_clock_set_back_does_not_duplicate(context):
    repo = OrderRepository(context.db)
    repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    repo.create_order(jalali_date="1404-05-02", created_at="x", items=_items())
    # operator sets the system date back to the previous day
    resumed = repo.create_order(jalali_date="1404-05-01", created_at="x", items=_items())
    assert resumed.daily_number == 1  # counter for that day continues


def test_multi_item_totals_stored_transactionally(context):
    repo = OrderRepository(context.db)
    order = repo.create_order(
        jalali_date="1404-05-01",
        created_at="x",
        items=[
            NewOrderItem(None, "برگر", 250_000, 2),
            NewOrderItem(None, "نوشابه", 80_000, 3),
        ],
    )
    assert order.total_amount == 2 * 250_000 + 3 * 80_000
    assert order.items_count == 5
    assert [i.line_total for i in order.items] == [500_000, 240_000]
