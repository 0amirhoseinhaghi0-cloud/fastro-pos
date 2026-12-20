"""Category rules: rename, reorder, safe deletion, order snapshots intact."""
from __future__ import annotations

import pytest

from fastro_pos.errors import CategoryInUseError, ValidationError
from fastro_pos.models.order import CartItem


def _clear_default_categories(context):
    """Tests control the category set explicitly."""
    for cat in context.categories.list_categories():
        context.categories.delete(int(cat.id))


def test_create_and_rename(context):
    _clear_default_categories(context)
    category = context.categories.create("میان‌وعده")
    context.categories.rename(int(category.id), "میان‌وعده ویژه")
    names = [c.name for c in context.categories.list_categories()]
    assert "میان‌وعده ویژه" in names


def test_duplicate_name_rejected(context):
    context.categories.create("دستهر")
    with pytest.raises(ValidationError, match="از قبل وجود دارد"):
        context.categories.create("دستهر")


def test_empty_name_rejected(context):
    with pytest.raises(ValidationError):
        context.categories.create("   ")


def test_delete_blocked_when_products_exist(context, add_product):
    category = context.categories.list_categories()[0]
    add_product("برگر", 100_000, category_id=int(category.id))
    with pytest.raises(CategoryInUseError) as excinfo:
        context.categories.delete(int(category.id))
    assert excinfo.value.product_count >= 1
    # category still there
    assert any(c.id == category.id for c in context.categories.list_categories())


def test_delete_with_product_move(context, add_product):
    cat_a = context.categories.create("دسته الف")
    cat_b = context.categories.create("دسته ب")
    product = add_product("پیتزا", 500_000, category_id=int(cat_a.id))
    context.categories.delete(int(cat_a.id), move_products_to=int(cat_b.id))

    assert not any(c.id == cat_a.id for c in context.categories.list_categories())
    moved = context.products.get_product(int(product.id))
    assert moved.category_id == int(cat_b.id)


def test_move_reorders_display(context):
    _clear_default_categories(context)
    a = context.categories.create("الف")
    b = context.categories.create("ب")
    c = context.categories.create("پ")
    context.categories.move(int(b.id), -1)  # ب goes above الف
    order = [cat.name for cat in context.categories.list_categories()]
    assert order == ["ب", "الف", "پ"]


def test_order_snapshot_survives_category_and_product_changes(context, add_product):
    category = context.categories.list_categories()[0]
    other = context.categories.create("دسته دوم")
    product = add_product("چیزبرگر", 320_000, category_id=int(category.id))
    order = context.orders.place_order([CartItem(int(product.id), 1)])

    # rename product, move it, delete the old category — order must stay intact
    context.products.save_product(
        product_id=int(product.id), name="چیزبرگر ویژه", price=999_999,
        category_id=int(other.id),
    )
    context.categories.delete(int(category.id))

    reloaded = context.orders.get_order(int(order.id))
    assert reloaded.items[0].product_name == "چیزبرگر"
    assert reloaded.items[0].unit_price == 320_000
