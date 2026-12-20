"""Versioned schema migrations.

``MIGRATIONS`` maps schema version → SQL script. The runner applies pending
scripts inside a transaction and records the new version in ``schema_version``.
To evolve the schema in the future, add a new entry (e.g. ``2: "ALTER TABLE
..."``) — never edit an existing version.
"""
from __future__ import annotations

from ..database.connection import Database
from ..errors import DatabaseError

SCHEMA_V1 = """
CREATE TABLE categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX idx_categories_name ON categories(name);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    price INTEGER NOT NULL CHECK (price >= 0),
    category_id INTEGER NOT NULL REFERENCES categories(id),
    image_path TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_active ON products(is_deleted, is_active);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    daily_number INTEGER NOT NULL CHECK (daily_number >= 0),
    jalali_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    total_amount INTEGER NOT NULL CHECK (total_amount >= 0),
    items_count INTEGER NOT NULL CHECK (items_count > 0),
    status TEXT NOT NULL DEFAULT 'valid' CHECK (status IN ('valid', 'void')),
    print_status TEXT NOT NULL DEFAULT 'pending' CHECK (print_status IN ('pending', 'printed', 'failed')),
    print_attempts INTEGER NOT NULL DEFAULT 0,
    last_print_at TEXT,
    voided_at TEXT,
    UNIQUE (jalali_date, daily_number)
);
CREATE INDEX idx_orders_date ON orders(jalali_date);
CREATE INDEX idx_orders_created ON orders(created_at);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id),
    product_name TEXT NOT NULL CHECK (length(trim(product_name)) > 0),
    unit_price INTEGER NOT NULL CHECK (unit_price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    line_total INTEGER NOT NULL CHECK (line_total >= 0),
    position INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_items_order ON order_items(order_id);
CREATE INDEX idx_items_product ON order_items(product_id);

CREATE TABLE daily_counters (
    jalali_date TEXT PRIMARY KEY,
    last_number INTEGER NOT NULL DEFAULT -1
);

CREATE TABLE app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

MIGRATIONS: dict[int, str] = {1: SCHEMA_V1}

REQUIRED_TABLES = (
    "categories",
    "products",
    "orders",
    "order_items",
    "daily_counters",
    "app_settings",
    "schema_version",
)


def run_migrations(db: Database) -> int:
    """Bring the database up to the latest schema version; returns the version."""
    db.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)"
    )
    row = db.query_one("SELECT version FROM schema_version LIMIT 1")
    current = int(row["version"]) if row else 0

    for version in sorted(MIGRATIONS):
        if version <= current:
            continue
        script = MIGRATIONS[version]
        try:
            with db.transaction() as cur:
                for statement in _split_statements(script):
                    cur.execute(statement)
                cur.execute("DELETE FROM schema_version")
                cur.execute("INSERT INTO schema_version(version) VALUES (?)", (version,))
        except Exception as exc:
            raise DatabaseError(
                f"اجرای مهاجرت نسخه {version} دیتابیس ناموفق بود: {exc}"
            ) from exc
        current = version
    return current


def current_version(db: Database) -> int:
    row = db.query_one("SELECT version FROM schema_version LIMIT 1")
    return int(row["version"]) if row else 0


def _split_statements(script: str) -> list[str]:
    statements = [s.strip() for s in script.split(";")]
    return [s for s in statements if s]
