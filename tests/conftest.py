"""Shared fixtures: isolated data dir + full app context per test."""
from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # headless UI tests

import pytest


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "data"
    directory.mkdir()
    return directory


@pytest.fixture()
def context(data_dir: Path):
    from fastro_pos.context import AppContext

    context = AppContext.create(data_dir=data_dir)
    yield context
    context.close()


@pytest.fixture()
def first_category_id(context) -> int:
    return int(context.categories.list_categories()[0].id)


@pytest.fixture()
def add_product(context, first_category_id):
    def _add(name: str, price: int, active: bool = True, category_id: int | None = None):
        return context.products.save_product(
            name=name,
            price=price,
            category_id=category_id or first_category_id,
            is_active=active,
        )

    return _add
