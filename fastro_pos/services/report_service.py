from __future__ import annotations

from ..database.connection import Database
from ..errors import ValidationError
from ..jalali import parse_jalali_date_str


class ReportService:
    """Sales reports — valid orders only (voided orders never count)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _normalize(date_value: str | None, label: str) -> str | None:
        if date_value in (None, ""):
            return None
        parsed = parse_jalali_date_str(date_value)
        if parsed is None:
            raise ValidationError(f"{label} نامعتبر است (مثال صحیح: ۱۴۰۴/۱۰/۲۹).")
        return parsed

    @staticmethod
    def _row_to_dict(row, keys: tuple[str, ...]) -> dict:
        return {key: row[key] for key in keys}

    # -- daily ----------------------------------------------------------------

    def daily_report(self, date_value: str) -> dict:
        date_str = self._normalize(date_value, "تاریخ")
        if date_str is None:
            raise ValidationError("برای گزارش روزانه باید یک تاریخ انتخاب شود.")

        registered = self._db.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE jalali_date = ?", (date_str,)
        )["n"]
        valid = self._db.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE jalali_date = ? AND status = 'valid'",
            (date_str,),
        )["n"]
        voided = self._db.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE jalali_date = ? AND status = 'void'",
            (date_str,),
        )["n"]
        sales = self._db.query_one(
            "SELECT COALESCE(SUM(total_amount), 0) AS s FROM orders"
            " WHERE jalali_date = ? AND status = 'valid'",
            (date_str,),
        )["s"]
        items_sold = self._db.query_one(
            "SELECT COALESCE(SUM(oi.quantity), 0) AS n FROM order_items oi"
            " JOIN orders o ON o.id = oi.order_id"
            " WHERE o.jalali_date = ? AND o.status = 'valid'",
            (date_str,),
        )["n"]
        # average valid order amount: total valid sales ÷ valid order count
        average = int(round(sales / valid)) if valid else 0
        return {
            "registered": int(registered),
            "valid": int(valid),
            "voided": int(voided),
            "total_sales": int(sales),
            "items_sold": int(items_sold),
            "average_order": average,
        }

    # -- monthly ----------------------------------------------------------------

    def monthly_report(self, jy: int, jm: int) -> dict:
        if not (1200 <= jy <= 1600 and 1 <= jm <= 12):
            raise ValidationError("سال/ماه نامعتبر است.")
        prefix = f"{jy:04d}-{jm:02d}-%"

        registered = self._db.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE jalali_date LIKE ?", (prefix,)
        )["n"]
        valid = self._db.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE jalali_date LIKE ? AND status = 'valid'",
            (prefix,),
        )["n"]
        sales = self._db.query_one(
            "SELECT COALESCE(SUM(total_amount), 0) AS s FROM orders"
            " WHERE jalali_date LIKE ? AND status = 'valid'",
            (prefix,),
        )["s"]
        rows = self._db.query_all(
            "SELECT oi.product_name AS name, SUM(oi.quantity) AS qty,"
            " SUM(oi.line_total) AS total"
            " FROM order_items oi JOIN orders o ON o.id = oi.order_id"
            " WHERE o.jalali_date LIKE ? AND o.status = 'valid'"
            " GROUP BY oi.product_name ORDER BY qty DESC LIMIT 10",
            (prefix,),
        )
        top_products = [
            {"name": r["name"], "qty": int(r["qty"]), "total": int(r["total"])} for r in rows
        ]
        average = int(round(sales / valid)) if valid else 0
        return {
            "registered": int(registered),
            "valid": int(valid),
            "total_sales": int(sales),
            "average_order": average,
            "top_products": top_products,
        }

    # -- product sales over a range -----------------------------------------------

    def product_sales(self, date_from: str | None = None, date_to: str | None = None) -> list[dict]:
        conditions = ["o.status = 'valid'"]
        params: list = []
        parsed_from = self._normalize(date_from, "از تاریخ")
        parsed_to = self._normalize(date_to, "تا تاریخ")
        if parsed_from:
            conditions.append("o.jalali_date >= ?")
            params.append(parsed_from)
        if parsed_to:
            conditions.append("o.jalali_date <= ?")
            params.append(parsed_to)
        rows = self._db.query_all(
            "SELECT oi.product_name AS name, SUM(oi.quantity) AS qty,"
            " SUM(oi.line_total) AS total"
            " FROM order_items oi JOIN orders o ON o.id = oi.order_id"
            " WHERE " + " AND ".join(conditions) +
            " GROUP BY oi.product_name ORDER BY qty DESC",
            params,
        )
        return [
            {"name": r["name"], "qty": int(r["qty"]), "total": int(r["total"])} for r in rows
        ]

    def date_bounds(self) -> tuple[str | None, str | None]:
        """Earliest and latest Jalali dates seen in orders (for UI defaults)."""
        row = self._db.query_one(
            "SELECT MIN(jalali_date) AS lo, MAX(jalali_date) AS hi FROM orders"
        )
        if row is None:
            return None, None
        return row["lo"], row["hi"]
