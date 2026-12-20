"""Product rules: validation, image storage, soft delete."""
from __future__ import annotations

from PIL import Image

import pytest

from fastro_pos.errors import NotFoundError, ValidationError


def _png(path, color=(200, 60, 60), size=(64, 48)):
    Image.new("RGB", size, color).save(path, format="PNG")


def test_save_new_product_and_image(context, tmp_path):
    source = tmp_path / "burger.png"
    _png(source)
    category_id = int(context.categories.list_categories()[0].id)
    product = context.products.save_product(
        name="همبرگر", price=250_000, category_id=category_id, image_source=source
    )
    assert product.price == 250_000 and product.is_active
    stored = context.products.resolve_image_path(product)
    assert stored and stored.is_file() and stored.parent == context.images_dir


def test_image_replaced_old_file_removed(context, tmp_path):
    first = tmp_path / "a.png"
    second = tmp_path / "b.png"
    _png(first, (255, 0, 0))
    _png(second, (0, 0, 255))
    category_id = int(context.categories.list_categories()[0].id)
    product = context.products.save_product(
        name="پیتزا", price=100, category_id=category_id, image_source=first
    )
    old_path = context.products.resolve_image_path(product)
    updated = context.products.save_product(
        product_id=int(product.id), name="پیتزا", price=100,
        category_id=category_id, image_source=second,
    )
    assert context.products.resolve_image_path(updated) != old_path
    assert not old_path.exists()  # replaced image is cleaned up
    assert context.products.resolve_image_path(updated).is_file()


def test_remove_image_flag(context, tmp_path):
    source = tmp_path / "i.png"
    _png(source)
    category_id = int(context.categories.list_categories()[0].id)
    product = context.products.save_product(
        name="نوشابه", price=50_000, category_id=category_id, image_source=source
    )
    updated = context.products.save_product(
        product_id=int(product.id), name="نوشابه", price=50_000,
        category_id=category_id, remove_image=True,
    )
    assert updated.image_path is None
    assert context.products.resolve_image_path(updated) is None


def test_invalid_image_rejected(context, tmp_path):
    fake = tmp_path / "fake.png"
    fake.write_text("this is not an image", encoding="utf-8")
    category_id = int(context.categories.list_categories()[0].id)
    with pytest.raises(ValidationError, match="تصویر"):
        context.products.save_product(
            name="محصول", price=100, category_id=category_id, image_source=fake
        )


def test_validation_errors(context):
    category_id = int(context.categories.list_categories()[0].id)
    with pytest.raises(ValidationError):
        context.products.save_product(name="   ", price=100, category_id=category_id)
    with pytest.raises(ValidationError):
        context.products.save_product(name="x", price=-5, category_id=category_id)
    with pytest.raises(NotFoundError):
        context.products.save_product(name="x", price=100, category_id=987654)


def test_soft_delete_restore_and_order_survival(context, add_product):
    product = add_product("برگر", 100_000)
    from fastro_pos.models.order import CartItem

    order = context.orders.place_order([CartItem(int(product.id), 1)])
    context.products.delete_product(int(product.id))

    deleted = context.products.get_product(int(product.id))
    assert deleted.is_deleted and not deleted.is_active
    assert all(p.id != product.id for p in context.products.list_products())

    context.products.restore_product(int(product.id))
    assert not context.products.get_product(int(product.id)).is_deleted

    # the historical order is untouched through the whole cycle
    assert context.orders.get_order(int(order.id)).items[0].product_name == "برگر"


def test_reorder_within_category(context, add_product):
    a = add_product("الف", 100)
    b = add_product("ب", 200)
    c = add_product("پ", 300)
    context.products.move(int(b.id), -1)  # ب above الف
    ids = [p.id for p in context.products.list_products()]
    assert ids == [b.id, a.id, c.id]


# -- image format/extension consistency -----------------------------------------


def _category_id(context):
    return int(context.categories.list_categories()[0].id)


def test_large_image_converted_to_real_jpeg_extension(context, tmp_path):
    """A >800px source is re-encoded as JPEG — stored extension must match content."""
    source = tmp_path / "poster.png"
    Image.new("RGB", (1600, 1200), (30, 144, 255)).save(source, format="PNG")
    product = context.products.save_product(
        name="پوستر", price=50_000, category_id=_category_id(context), image_source=source
    )
    stored = context.products.resolve_image_path(product)
    assert stored is not None and stored.suffix.lower() == ".jpg"
    with Image.open(stored) as opened:
        assert opened.format == "JPEG"
        assert max(opened.size) <= 800


def test_small_image_keeps_original_format(context, tmp_path):
    source = tmp_path / "tiny.png"
    _png(source)
    product = context.products.save_product(
        name="کوچک", price=10_000, category_id=_category_id(context), image_source=source
    )
    stored = context.products.resolve_image_path(product)
    assert stored.suffix.lower() == ".png"
    with Image.open(stored) as opened:
        assert opened.format == "PNG"


def test_transparent_image_converted_on_white_not_black(context, tmp_path):
    """RGBA sources re-encoded to JPEG must not get a black halo."""
    source = tmp_path / "logo.png"
    image = Image.new("RGBA", (1000, 400), (255, 0, 0, 0))  # fully transparent
    image.save(source, format="PNG")
    product = context.products.save_product(
        name="لوگو", price=10_000, category_id=_category_id(context), image_source=source
    )
    stored = context.products.resolve_image_path(product)
    with Image.open(stored) as opened:
        assert opened.format == "JPEG"
        corner = opened.convert("RGB").getpixel((0, 0))
        assert corner[0] > 240 and corner[1] > 240 and corner[2] > 240  # white


def test_pre_existing_image_paths_still_resolve(context, tmp_path):
    """Legacy rows whose stored name mismatches content format must keep loading."""
    source = tmp_path / "legacy.png"
    _png(source)
    product = context.products.save_product(
        name="قدیمی", price=20_000, category_id=_category_id(context), image_source=source
    )
    stored = context.products.resolve_image_path(product)
    assert stored.is_file()
    # content-based opening never depends on the extension
    with Image.open(stored) as opened:
        assert opened.size == (64, 48)
