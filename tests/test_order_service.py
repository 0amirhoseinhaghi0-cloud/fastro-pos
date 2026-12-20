"""Order service rules: validation, price snapshot, void, print status."""
from __future__ import annotations

from datetime import datetime

import pytest

from fastro_pos.errors import ValidationError
from fastro_pos.jalali import normalize_date, today_jalali
from fastro_pos.models.enums import OrderStatus, PrintStatus
from fastro_pos.models.order import CartItem
from fastro_pos.repositories.order_repository import OrderRepository
from fastro_pos.repositories.product_repository import ProductRepository


class _FakeClock:
    def __init__(self, moment: datetime) -> None:
        self._moment = moment

    def __call__(self) -> datetime:
        return self._moment


def test_single_item_order(context, add_product):
    burger = add_product("برگر", 250_000)
    order = context.orders.place_order([CartItem(int(burger.id), 2)])
    assert order.total_amount == 500_000
    assert order.items_count == 2
    assert order.status is OrderStatus.VALID
    assert order.print_status is PrintStatus.PENDING
    assert order.jalali_date == normalize_date(*today_jalali())


def test_multi_item_order_totals(context, add_product):
    burger = add_product("برگر", 250_000)
    drink = add_product("نوشابه", 80_000)
    order = context.orders.place_order(
        [CartItem(int(burger.id), 2), CartItem(int(drink.id), 3)]
    )
    assert order.total_amount == 2 * 250_000 + 3 * 80_000
    assert order.items_count == 5


def test_empty_cart_rejected(context):
    with pytest.raises(ValidationError):
        context.orders.place_order([])


def test_zero_quantity_rejected(context, add_product):
    product = add_product("برگر", 100_000)
    with pytest.raises(ValidationError):
        context.orders.place_order([CartItem(int(product.id), 0)])


def test_inactive_product_rejected(context, add_product):
    product = add_product("پیتزا", 500_000, active=False)
    with pytest.raises(ValidationError, match="در دسترس نیست"):
        context.orders.place_order([CartItem(int(product.id), 1)])


def test_price_snapshot_survives_price_change_and_rename(context, add_product):
    product = add_product("برگر مخصوص", 250_000)
    order = context.orders.place_order([CartItem(int(product.id), 1)])

    context.products.save_product(
        product_id=int(product.id),
        name="برگر ویژه",
        price=400_000,
        category_id=int(product.category_id),
    )
    reloaded = context.orders.get_order(int(order.id))
    assert reloaded.items[0].product_name == "برگر مخصوص"  # snapshot name
    assert reloaded.items[0].unit_price == 250_000  # snapshot price
    assert reloaded.total_amount == 250_000


def test_snapshot_survives_product_deletion(context, add_product):
    product = add_product("ساندویچ", 300_000)
    order = context.orders.place_order([CartItem(int(product.id), 2)])
    context.products.delete_product(int(product.id))

    reloaded = context.orders.get_order(int(order.id))
    assert reloaded.items[0].product_name == "ساندویچ"
    assert reloaded.items[0].unit_price == 300_000
    assert reloaded.total_amount == 600_000


def test_service_uses_injected_clock(context, add_product):
    product = add_product("برگر", 100_000)
    fixed = datetime(2025, 3, 21, 14, 30, 0)  # = 1404-01-01
    from fastro_pos.services.order_service import OrderService

    service = OrderService(
        OrderRepository(context.db), ProductRepository(context.db), clock=_FakeClock(fixed)
    )
    order = service.place_order([CartItem(int(product.id), 1)])
    assert order.jalali_date == "1404-01-01"
    assert order.created_at == "2025-03-21 14:30:00"


def test_void_order_excludes_from_revenue(context, add_product):
    product = add_product("برگر", 100_000)
    order = context.orders.place_order([CartItem(int(product.id), 2)])
    context.orders.void_order(int(order.id))

    reloaded = context.orders.get_order(int(order.id))
    assert reloaded.is_void
    assert reloaded.voided_at  # timestamp recorded, record kept

    daily = context.reports.daily_report(context.orders.today_jalali())
    assert daily["registered"] == 1
    assert daily["voided"] == 1
    assert daily["valid"] == 0
    assert daily["total_sales"] == 0


def test_void_is_idempotent(context, add_product):
    product = add_product("برگر", 100_000)
    order = context.orders.place_order([CartItem(int(product.id), 1)])
    context.orders.void_order(int(order.id))
    context.orders.void_order(int(order.id))  # second call must not fail
    assert context.orders.get_order(int(order.id)).is_void


def test_search_filters(context, add_product):
    product = add_product("برگر", 100_000)
    context.orders.place_order([CartItem(int(product.id), 1)])
    context.orders.place_order([CartItem(int(product.id), 2)])

    found = context.orders.search_orders(daily_number="1")
    assert len(found) == 1 and found[0].daily_number == 1
    with pytest.raises(ValidationError):
        context.orders.search_orders(date_from="نامعتبر")


def test_print_status_transitions(context, add_product):
    product = add_product("برگر", 100_000)
    order = context.orders.place_order([CartItem(int(product.id), 1)])
    repo = OrderRepository(context.db)

    repo.set_print_result(int(order.id), ok=False)
    failed = context.orders.get_order(int(order.id))
    assert failed.print_status is PrintStatus.FAILED
    assert failed.print_attempts == 1

    repo.set_print_result(int(order.id), ok=True)
    printed = context.orders.get_order(int(order.id))
    assert printed.print_status is PrintStatus.PRINTED
    assert printed.print_attempts == 2
    assert printed.last_print_at
