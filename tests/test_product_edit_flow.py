"""Product edit flow: the edit button must survive ANY number of consecutive
edits, every field always changeable, image replaceable, no silent failures.

Covers the reported bug: edit + save (all fields incl. image) broke
re-editing. The failure class was silent non-FastroError exceptions (locked
image file on Windows, PIL bombs) plus old-image deletion before the DB
commit — both are pinned here by regression tests.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6.QtWidgets")

from PIL import Image  # noqa: E402
from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton  # noqa: E402

from fastro_pos.errors import DatabaseError  # noqa: E402
from fastro_pos.repositories.product_repository import ProductRepository  # noqa: E402
from fastro_pos.ui.product_dialog import ProductDialog  # noqa: E402
from fastro_pos.ui.products_view import ProductsPage  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


# -- helpers ---------------------------------------------------------------------


def _make_png(path: Path, size=(500, 400), color=(200, 30, 30)) -> None:
    Image.new("RGB", size, color).save(path, format="PNG")


def _save_button(dialog: ProductDialog) -> QPushButton:
    for btn in dialog.findChildren(QPushButton):
        if btn.objectName() == "Primary":
            return btn
    raise AssertionError("save (Primary) button not found in dialog")


def _pick_image_button(dialog: ProductDialog) -> QPushButton:
    for btn in dialog.findChildren(QPushButton):
        if btn.text().startswith("انتخاب"):
            return btn
    raise AssertionError("pick-image button not found in dialog")


def _edit_button(page: ProductsPage, row: int = 0) -> QPushButton:
    widget = page._table.cellWidget(row, 5)
    for btn in widget.findChildren(QPushButton):
        if btn.text() == "ویرایش":
            return btn
    raise AssertionError(f"edit button not found on row {row}")


def _managed_files(context) -> set[str]:
    return {p.name for p in Path(context.images_dir).iterdir() if p.is_file()}


@pytest.fixture()
def dialog_env(monkeypatch):
    """Patch modal exec → run the same slot the Save button runs; count opens."""
    state = {"count": 0, "instance": None, "errors": [], "view_errors": []}
    real_init = ProductDialog.__init__

    def counting_init(self, *a, **k):
        state["count"] += 1
        state["instance"] = self
        real_init(self, *a, **k)

    def fake_exec(self):
        """Stand-in for the modal loop: the dialog stays OPEN (result 0 =
        cancelled); the test drives the Save button itself afterwards."""
        return 0

    monkeypatch.setattr(ProductDialog, "__init__", counting_init)
    monkeypatch.setattr(ProductDialog, "exec", fake_exec)
    monkeypatch.setattr(
        "fastro_pos.ui.product_dialog.show_error",
        lambda parent, text, **k: state["errors"].append(text),
        raising=False,
    )
    monkeypatch.setattr(
        "fastro_pos.ui.products_view.show_error",
        lambda parent, text, **k: state["view_errors"].append(text),
        raising=False,
    )
    return state


# -- the core scenario from the bug report ---------------------------------------


def test_edit_button_survives_12_consecutive_full_field_edits(
    context, qapp, monkeypatch, tmp_path, dialog_env
):
    page = ProductsPage(context)
    page.refresh()
    cat_ids = [int(c.id) for c in context.categories.list_categories()]

    img0 = tmp_path / "img0.png"
    _make_png(img0, color=(10, 20, 30))
    monkeypatch.setattr(
        "fastro_pos.ui.product_dialog.QFileDialog.getOpenFileName",
        staticmethod(lambda *a, **k: (str(img0), "")),
        raising=False,
    )

    # create the product with ALL fields through the real dialog
    dlg = ProductDialog(context, parent=page)
    dlg._name.setText("همبرگر مخصوص")
    dlg._price.setText("350000")
    dlg._category.setCurrentIndex(dlg._category.findData(cat_ids[0]))
    _pick_image_button(dlg).click()
    _save_button(dlg).click()
    assert dlg.result() == 1

    products = context.products.list_products()
    assert len(products) == 1
    pid = int(products[0].id)
    assert products[0].image_path, "product must have an image after creation"

    N = 12
    for i in range(1, N + 1):
        dialog_env["count"] = 0
        dialog_env["instance"] = None
        dialog_env["errors"].clear()

        page.refresh()
        _edit_button(page, 0).click()
        if dialog_env["view_errors"]:
            pytest.fail(f"round {i}: edit dialog failed to open: {dialog_env['view_errors']}")
        assert dialog_env["count"] == 1, (
            f"round {i}: clicking ویرایش did not open the edit dialog"
        )
        assert not dialog_env["errors"], f"round {i}: unexpected error {dialog_env['errors']}"
        dlg = dialog_env["instance"]

        # alternate small (direct copy) and big (JPEG re-encode) sources
        if i % 3 == 0:
            img = tmp_path / f"img{i}.jpg"
            _make_png(img, size=(2200, 1600), color=(i * 17 % 255, 90, 60))
        else:
            img = tmp_path / f"img{i}.png"
            _make_png(img, size=(500, 400), color=(i * 17 % 255, 90, 60))
        monkeypatch.setattr(
            "fastro_pos.ui.product_dialog.QFileDialog.getOpenFileName",
            staticmethod(lambda *a, **k: (str(img), "")),
            raising=False,
        )
        _pick_image_button(dlg).click()

        new_name = f"برger تند {i}"
        new_price = 100_000 + i * 25_000
        new_cat = cat_ids[i % len(cat_ids)]
        dlg._name.setText(new_name)
        dlg._price.setText(str(new_price))
        dlg._category.setCurrentIndex(dlg._category.findData(new_cat))
        dlg._active.setChecked(i % 2 == 0)

        _save_button(dlg).click()

        p = context.products.get_product(pid)
        assert p.name == new_name, f"round {i}: name not saved ({p.name!r})"
        assert int(p.price) == new_price, f"round {i}: price not saved ({p.price})"
        assert int(p.category_id) == new_cat, f"round {i}: category not saved"
        assert p.is_active == (i % 2 == 0), f"round {i}: active flag wrong"
        assert p.image_path and (Path(context.images_dir) / p.image_path).is_file(), (
            f"round {i}: stored image missing"
        )
        after = _managed_files(context)
        assert len(after) == 1, f"round {i}: orphan images left behind: {after}"

        page.refresh()
        assert page._table.item(0, 1).text() == new_name

    assert dialog_env["count"] == 1  # the 12th edit still opened cleanly


def test_edit_form_prefills_current_values(context, qapp, tmp_path, dialog_env):
    page = ProductsPage(context)
    page.refresh()
    cat_ids = [int(c.id) for c in context.categories.list_categories()]
    img = tmp_path / "logo.png"
    _make_png(img, color=(1, 2, 3))
    product = context.products.save_product(
        name="پیش‌فرض", price=123_456, category_id=cat_ids[0],
        is_active=False, image_source=img,
    )

    page.refresh()
    _edit_button(page, 0).click()
    dlg = dialog_env["instance"]
    assert dlg._name.text() == "پیش‌فرض"
    assert dlg._price_value() == 123_456
    assert "," in dlg._price.text()  # grouped display
    assert dlg._category.currentData() == cat_ids[0]
    assert dlg._active.isChecked() is False
    assert not dlg._preview.pixmap().isNull()  # current image previewed
    assert int(product.id) >= 1


# -- silent-failure class #1: locked image file (Windows file lock) ---------------


def test_locked_image_file_shows_error_and_edit_stays_usable(
    context, qapp, monkeypatch, tmp_path, dialog_env
):
    page = ProductsPage(context)
    page.refresh()
    cat_id = int(context.categories.list_categories()[0].id)
    first = tmp_path / "first.png"
    _make_png(first, color=(9, 9, 9))
    product = context.products.save_product(
        name="قفل‌دار", price=50_000, category_id=cat_id, image_source=first
    )
    original_image = product.image_path

    second = tmp_path / "second.png"
    _make_png(second, color=(8, 8, 8))
    monkeypatch.setattr(
        "fastro_pos.ui.product_dialog.QFileDialog.getOpenFileName",
        staticmethod(lambda *a, **k: (str(second), "")),
        raising=False,
    )

    page.refresh()
    _edit_button(page, 0).click()
    dlg = dialog_env["instance"]
    _pick_image_button(dlg).click()

    def locked_copy(src, dst, **kwargs):
        raise PermissionError(13, "The process cannot access the file")

    real_copyfile = shutil.copyfile
    monkeypatch.setattr(shutil, "copyfile", locked_copy)
    _save_button(dlg).click()

    # the failure is VISIBLE, not silent; dialog stays open and usable
    assert dialog_env["errors"], "a locked image file must show a message"
    assert "تصویر" in dialog_env["errors"][-1]
    assert dlg.result() != 1  # dialog did not pretend to succeed
    same = context.products.get_product(int(product.id))
    assert same.image_path == original_image  # nothing corrupted
    assert (Path(context.images_dir) / original_image).is_file()

    # the operator unblocks the file and retries — no restart needed
    monkeypatch.setattr(shutil, "copyfile", real_copyfile)
    _save_button(dlg).click()
    assert dlg.result() == 1
    updated = context.products.get_product(int(product.id))
    assert updated.image_path != original_image
    assert (Path(context.images_dir) / updated.image_path).is_file()
    assert not (Path(context.images_dir) / original_image).exists()


# -- silent-failure class #2: corrupt image file -----------------------------------


def test_corrupt_image_file_shows_error_and_edit_stays_usable(
    context, qapp, monkeypatch, tmp_path, dialog_env
):
    page = ProductsPage(context)
    page.refresh()
    cat_id = int(context.categories.list_categories()[0].id)
    good = tmp_path / "good.png"
    _make_png(good, color=(7, 7, 7))
    product = context.products.save_product(
        name="خراب‌پذیر", price=30_000, category_id=cat_id, image_source=good
    )
    original_image = product.image_path

    fake = tmp_path / "fake.png"
    fake.write_text("not an image at all", encoding="utf-8")
    monkeypatch.setattr(
        "fastro_pos.ui.product_dialog.QFileDialog.getOpenFileName",
        staticmethod(lambda *a, **k: (str(fake), "")),
        raising=False,
    )

    page.refresh()
    _edit_button(page, 0).click()
    dlg = dialog_env["instance"]
    _pick_image_button(dlg).click()
    _save_button(dlg).click()

    assert dialog_env["errors"], "a corrupt image must show a message"
    assert dlg.result() != 1
    assert context.products.get_product(int(product.id)).image_path == original_image

    # retry with a real image works immediately
    better = tmp_path / "better.png"
    _make_png(better, color=(6, 6, 6))
    monkeypatch.setattr(
        "fastro_pos.ui.product_dialog.QFileDialog.getOpenFileName",
        staticmethod(lambda *a, **k: (str(better), "")),
        raising=False,
    )
    _pick_image_button(dlg).click()
    _save_button(dlg).click()
    assert dlg.result() == 1
    updated = context.products.get_product(int(product.id))
    assert updated.image_path != original_image
    assert updated.image_path is not None and (
        Path(context.images_dir) / updated.image_path
    ).is_file()


# -- data integrity: DB commit is the source of truth for the image file ----------


def test_failed_db_update_keeps_previous_image_file(context, monkeypatch, tmp_path):
    from fastro_pos.errors import ValidationError

    cat_id = int(context.categories.list_categories()[0].id)
    first = tmp_path / "a.png"
    _make_png(first, color=(5, 5, 5))
    product = context.products.save_product(
        name="پایدار", price=10_000, category_id=cat_id, image_source=first
    )
    old_name = product.image_path
    old_file = Path(context.images_dir) / old_name

    second = tmp_path / "b.png"
    _make_png(second, color=(4, 4, 4))

    def broken_update(self, product_id, fields):
        raise DatabaseError("شبیه‌سازی قطع دیتابیس")

    monkeypatch.setattr(ProductRepository, "update_fields", broken_update)
    with pytest.raises(DatabaseError):
        context.products.save_product(
            product_id=int(product.id), name="پایدار", price=11_000,
            category_id=cat_id, image_source=second,
        )
    monkeypatch.undo()

    # row unchanged, previous image file still on disk, no staged orphan left
    p = context.products.get_product(int(product.id))
    assert p.image_path == old_name and p.price == 10_000
    assert old_file.is_file()
    assert _managed_files(context) == {old_name}

    # and a retry right after succeeds
    updated = context.products.save_product(
        product_id=int(product.id), name="پایدار", price=11_000,
        category_id=cat_id, image_source=second,
    )
    assert updated.price == 11_000
    assert not old_file.exists()
    assert (Path(context.images_dir) / updated.image_path).is_file()


# -- price parsing with a Persian/Arabic-keyboard Windows IME ----------------------


def test_price_accepts_arabic_and_persian_digits(context, qapp, tmp_path, dialog_env):
    page = ProductsPage(context)
    page.refresh()
    cat_id = int(context.categories.list_categories()[0].id)
    context.products.save_product(name="ارقام", price=1, category_id=cat_id)

    page.refresh()
    _edit_button(page, 0).click()
    dlg = dialog_env["instance"]

    dlg._price.setText("۳۵۰,۰۰۰")     # Persian digits (dialog's own display)
    assert dlg._price_value() == 350_000
    dlg._price.setText("٣٥٠٬٠٠٠")     # ARABIC digits + Arabic thousand sep (IME)
    assert dlg._price_value() == 350_000
    dlg._price.setText("350000")      # plain latin
    assert dlg._price_value() == 350_000

    # and a full save round-trips the value
    dlg._price.setText("٣٥٠٠٠٠")
    dlg._name.setText("ارقام")
    dlg._category.setCurrentIndex(dlg._category.findData(cat_id))
    _save_button(dlg).click()
    assert dlg.result() == 1
    assert context.products.list_products()[0].price == 350_000


# -- form state hygiene: closed dialogs never linger -------------------------------


def test_closed_edit_dialogs_do_not_accumulate(context, qapp, tmp_path, dialog_env):
    page = ProductsPage(context)
    page.refresh()
    cat_id = int(context.categories.list_categories()[0].id)
    context.products.save_product(name="چندباره", price=20_000, category_id=cat_id)

    for _ in range(4):
        page.refresh()
        _edit_button(page, 0).click()
        dlg = dialog_env["instance"]
        dlg._name.setText("چندباره")
        _save_button(dlg).click()
        assert dlg.result() == 1
        qapp.processEvents()
        # let WA_DeleteOnClose's deleteLater actually run
        qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    assert not page.findChildren(QDialog), (
        "each edit must open a fresh dialog; closed ones must be freed"
    )


# -- restart persistence -----------------------------------------------------------


def test_edit_survives_app_restart(context, qapp, tmp_path, data_dir):
    from fastro_pos.context import AppContext

    cat_id = int(context.categories.list_categories()[0].id)
    img = tmp_path / "restart.png"
    _make_png(img, color=(5, 120, 250))
    pid = context.products.save_product(
        name="قبل از ری‌استارت", price=123_000, category_id=cat_id, image_source=img,
    ).id
    context.close()

    fresh = AppContext.create(data_dir=data_dir)
    try:
        p = fresh.products.get_product(int(pid))
        assert p.name == "قبل از ری‌استارت" and p.price == 123_000
        assert (Path(fresh.images_dir) / p.image_path).is_file()

        page = ProductsPage(fresh)
        page.refresh()
        widget = page._table.cellWidget(0, 5)
        assert widget is not None, "table must contain the product after restart"
        assert page._table.item(0, 1).text() == "قبل از ری‌استارت"
    finally:
        fresh.close()
