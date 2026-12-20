"""Composition root (dependency injection) — wires db, repos and services."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import constants as c
from .config import paths
from .database.connection import Database
from .database.migrations import run_migrations
from .errors import DatabaseError
from .repositories.category_repository import CategoryRepository
from .repositories.order_repository import OrderRepository
from .repositories.product_repository import ProductRepository
from .repositories.settings_repository import SettingsRepository
from .services.backup_service import BackupService
from .services.category_service import CategoryService
from .services.order_service import OrderService
from .services.print_service import PrintService
from .services.product_service import ProductService
from .services.report_service import ReportService
from .services.settings_service import SettingsService
from .utils.autostart import AutoStartManager


@dataclass
class AppContext:
    """Every layer is injected through constructors — no globals."""

    db: Database
    data_dir: Path
    images_dir: Path
    settings: SettingsService
    categories: CategoryService
    products: ProductService
    orders: OrderService
    reports: ReportService
    backup: BackupService
    printing: PrintService
    autostart: AutoStartManager

    @classmethod
    def create(cls, data_dir: Path | None = None) -> "AppContext":
        data_dir = Path(data_dir) if data_dir else paths.get_data_dir()
        images_dir = paths.get_images_dir(data_dir)

        db = Database(paths.get_db_path(data_dir))
        run_migrations(db)

        settings_repo = SettingsRepository(db)
        category_repo = CategoryRepository(db)
        product_repo = ProductRepository(db)
        order_repo = OrderRepository(db)

        settings = SettingsService(settings_repo)
        categories = CategoryService(category_repo, product_repo)
        products = ProductService(product_repo, category_repo, images_dir)
        orders = OrderService(order_repo, product_repo)
        reports = ReportService(db)
        backup = BackupService(db, settings, paths.get_backups_dir(data_dir))
        printing = PrintService(order_repo, settings, paths.get_asset_dir() / "fonts")

        context = cls(
            db=db,
            data_dir=data_dir,
            images_dir=images_dir,
            settings=settings,
            categories=categories,
            products=products,
            orders=orders,
            reports=reports,
            backup=backup,
            printing=printing,
            autostart=AutoStartManager(),
        )
        cls._ensure_default_categories(context)
        return context

    @staticmethod
    def _ensure_default_categories(context: "AppContext") -> None:
        if not context.categories.list_categories():
            for name in c.DEFAULT_CATEGORIES:
                context.categories.create(name)

    def close(self) -> None:
        self.db.close()
