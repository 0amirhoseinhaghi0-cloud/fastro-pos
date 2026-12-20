"""Reports: daily/monthly/product sales — voided orders never count."""
from __future__ import annotations

import pytest

from fastro_pos.errors import ValidationError
from fastro_pos.models.order import CartItem
from fastro_pos.repositories.order_repository import NewOrderItem, OrderRepository


def _prepare(context, add_product):
    burger = add_product("برگر", 200_000)
    pizza = add_product("پیتزا", 600_000)
    return int(burger.id), int(pizza.id)


def test_daily_report_counts(context, add_product):
    burger, pizza = _prepare(context, add_product)
    today = context.orders.today_jalali()

    first = context.orders.place_order([CartItem(burger, 2), CartItem(pizza, 1)])
    context.orders.place_order([CartItem(burger, 1)])
    context.orders.void_order(int(first.id))

    report = context.reports.daily_report(today)
    assert report["registered"] == 2
    assert report["valid"] == 1
    assert report["voided"] == 1
    assert report["total_sales"] == 200_000  # only the valid order
    assert report["items_sold"] == 1


def test_daily_report_requires_date(context):
    with pytest.raises(ValidationError):
        context.reports.daily_report("")
    with pytest.raises(ValidationError):
        context.reports.daily_report("bad-date")


def test_daily_report_average_order(context, add_product):
    """Average = valid sales ÷ valid orders; voided orders excluded."""
    burger, _pizza = _prepare(context, add_product)
    today = context.orders.today_jalali()

    context.orders.place_order([CartItem(burger, 1)])  # 200,000
    voided = context.orders.place_order([CartItem(burger, 5)])  # 1,000,000
    context.orders.void_order(int(voided.id))

    report = context.reports.daily_report(today)
    assert report["valid"] == 1
    assert report["total_sales"] == 200_000
    assert report["average_order"] == 200_000


def test_daily_report_average_without_orders_is_zero(context):
    report = context.reports.daily_report(context.orders.today_jalali())
    assert report["average_order"] == 0


def test_monthly_report(context, add_product):
    burger, pizza = _prepare(context, add_product)
    today = context.orders.today_jalali()
    year, month = int(today[:4]), int(today[5:7])

    context.orders.place_order([CartItem(burger, 1), CartItem(pizza, 2)])  # 1,400,000
    context.orders.place_order([CartItem(burger, 3)])  # 600,000

    report = context.reports.monthly_report(year, month)
    assert report["registered"] == 2
    assert report["valid"] == 2
    assert report["total_sales"] == 2_000_000
    assert report["average_order"] == 1_000_000
    top = report["top_products"]
    assert top[0]["name"] == "برگر" and top[0]["qty"] == 4  # 1 + 3 burgers
    assert top[1]["name"] == "پیتزا" and top[1]["qty"] == 2


def test_monthly_report_valid_vs_registered(context, add_product):
    """The monthly card 'سفارش‌های معتبر' must come from `valid`, not `registered`."""
    burger, _pizza = _prepare(context, add_product)
    today = context.orders.today_jalali()
    year, month = int(today[:4]), int(today[5:7])

    context.orders.place_order([CartItem(burger, 1)])  # valid — 200,000
    context.orders.place_order([CartItem(burger, 2)])  # valid — 400,000
    voided = context.orders.place_order([CartItem(burger, 10)])  # voided — excluded
    context.orders.void_order(int(voided.id))

    report = context.reports.monthly_report(year, month)
    assert report["registered"] == 3
    assert report["valid"] == 2
    assert report["total_sales"] == 600_000
    assert report["average_order"] == 300_000  # 600,000 ÷ 2 valid — NOT ÷ 3


def test_product_sales_range_and_snapshot_names(context, add_product):
    burger, pizza = _prepare(context, add_product)
    today = context.orders.today_jalali()

    context.orders.place_order([CartItem(burger, 2)])
    order = context.orders.place_order([CartItem(pizza, 1)])
    context.orders.void_order(int(order.id))

    # rename both products afterwards — reports must show snapshot names
    for pid, new_name in ((burger, "برگر جدید"), (pizza, "پیتزا جدید")):
        product = context.products.get_product(pid)
        context.products.save_product(
            product_id=pid, name=new_name, price=product.price, category_id=product.category_id
        )

    rows = context.reports.product_sales(today, today)
    by_name = {row["name"]: row for row in rows}
    assert "برگر" in by_name and by_name["برگر"]["qty"] == 2
    assert "پیتزا" not in by_name  # voided order excluded entirely
    assert by_name["برگر"]["total"] == 400_000


def test_product_sales_invalid_dates(context):
    with pytest.raises(ValidationError):
        context.reports.product_sales("1404/99/99")


def test_repo_level_fixed_dates(context):
    repo = OrderRepository(context.db)
    repo.create_order(
        jalali_date="1404-03-01",
        created_at="x",
        items=[NewOrderItem(None, " قدیمی ", 50_000, 2)],
    )
    rows = context.reports.product_sales("1404-03-01", "1404-03-31")
    assert rows[0]["name"] == "قدیمی"
    assert rows[0]["qty"] == 2
    assert context.reports.date_bounds()[0] == "1404-03-01"
