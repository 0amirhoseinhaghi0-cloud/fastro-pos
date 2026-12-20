# ساختار دیتابیس

- موتور: SQLite (فایل) با `journal_mode=WAL`، `synchronous=FULL`، `foreign_keys=ON`، `busy_timeout=10000`
- مسیر: `%LOCALAPPDATA%\FastROPOS\fastro.db`
- نسخه اسکیمای فعلی: **1** (جدول `schema_version`)
- واحد پول در همه فیلدها: **ریال، عدد صحیح**
- تاریخ‌ها: رشته شمسی `YYYY-MM-DD` (قابل مرتب‌سازی) و مهر زمانی محلی `YYYY-MM-DD HH:MM:SS`

## جداول

### categories — دسته‌بندی محصولات

| ستون | نوع | قید | توضیح |
| --- | --- | --- | --- |
| id | INTEGER | PK AUTOINCREMENT | |
| name | TEXT | NOT NULL, UNIQUE, `length(trim(name))>0` | نام دسته |
| sort_order | INTEGER | NOT NULL DEFAULT 0 | ترتیب نمایش |
| is_active | INTEGER | NOT NULL DEFAULT 1 | |
| created_at / updated_at | TEXT | NOT NULL | |

شاخص: `idx_categories_name` (یکتا).

### products — محصولات

| ستون | نوع | قید |
| --- | --- | --- |
| id | INTEGER | PK AUTOINCREMENT |
| name | TEXT | NOT NULL, `length(trim(name))>0` |
| price | INTEGER | NOT NULL, `CHECK(price>=0)` — ریال |
| category_id | INTEGER | NOT NULL, FK → categories(id) |
| image_path | TEXT | نام فایل نسبی در `product_images\` |
| is_active | INTEGER | NOT NULL DEFAULT 1 |
| is_deleted | INTEGER | NOT NULL DEFAULT 0 — **حذف منطقی** |
| sort_order | INTEGER | NOT NULL DEFAULT 0 |
| created_at / updated_at | TEXT | NOT NULL |

شاخص‌ها: `idx_products_category`، `idx_products_active(is_deleted, is_active)`.
حذف محصول هرگز رکورد را پاک نمی‌کند (`is_deleted=1`) تا FK و سوابق همیشه معتبر بمانند.

### orders — سفارش‌ها

| ستون | نوع | قید |
| --- | --- | --- |
| id | INTEGER | PK — شناسه داخلی یکتا و مستقل از شماره روزانه |
| daily_number | INTEGER | NOT NULL, `>=0` — شماره روزانه از 0000 |
| jalali_date | TEXT | NOT NULL — روز شمسی `YYYY-MM-DD` |
| created_at | TEXT | NOT NULL — تاریخ/ساعت لحظه ثبت |
| total_amount | INTEGER | NOT NULL, `>=0` |
| items_count | INTEGER | NOT NULL, `>0` — مانع سفارش خالی |
| status | TEXT | `CHECK(status IN ('valid','void'))` DEFAULT 'valid' |
| print_status | TEXT | `CHECK(print_status IN ('pending','printed','failed'))` DEFAULT 'pending' |
| print_attempts | INTEGER | NOT NULL DEFAULT 0 — تعداد تلاش‌های چاپ |
| last_print_at | TEXT | آخرین تلاش چاپ (چاپ مجدد قابل تشخیص است) |
| voided_at | TEXT | زمان ابطال |

قید یکتای حیاتی: **`UNIQUE (jalali_date, daily_number)`** — تکرار شماره در یک روز از هر مسیری غیرممکن است.
شاخص‌ها: `idx_orders_date`، `idx_orders_created`.

### order_items — اقلام اسنپ‌شات سفارش

| ستون | نوع | قید |
| --- | --- | --- |
| id | INTEGER | PK |
| order_id | INTEGER | NOT NULL, FK → orders(id) ON DELETE CASCADE |
| product_id | INTEGER | FK → products(id) (nullable برای حفظ تاریخچه) |
| product_name | TEXT | NOT NULL — **اسنپ‌شات نام** |
| unit_price | INTEGER | NOT NULL, `>=0` — **اسنپ‌شات قیمت (ریال)** |
| quantity | INTEGER | NOT NULL, `>0` |
| line_total | INTEGER | NOT NULL, `>=0` = unit_price × quantity |
| position | INTEGER | ترتیب ردیف در فاکتور |

این جدول عمداً کپی نام/قیمت را نگه می‌دارد: تغییر، غیرفعال‌سازی یا حذف محصول هیچ اثری روی فاکتورهای قبلی و گزارش‌های گذشته ندارد.

### daily_counters — شمارنده شماره روزانه

| ستون | نوع |
| --- | --- |
| jalali_date | TEXT PK |
| last_number | INTEGER NOT NULL DEFAULT -1 (اولین سفارش روز = 0) |

### app_settings — تنظیمات (کلید/مقدار)

| کلید | مقدار پیش‌فرض |
| --- | --- |
| restaurant_name | فست‌فود |
| receipt_footer | با تشکر از انتخاب شما |
| receipt_font_scale | normal (small/normal/large) |
| printer_name | "" (نام چاپگر ویندوز یا `file:<مسیر>` برای تست) |
| backup_dir | "" (خالی = `backups\` کنار دیتابیس) |
| auto_backup_enabled | 1 |
| backup_keep_count | 10 |

### schema_version

| ستون |
| --- |
| version INTEGER — نسخه فعلی اسکیما؛ اجراکننده مهاجرت بر اساس آن کار می‌کند |

## نمونه ترتیب عملیات ثبت سفارش (تراکنش واحد)

```
BEGIN IMMEDIATE
  1) خواندن/ایجاد daily_counters برای روز شمسی جاری → شماره = last+1
  2) INSERT orders (شماره، تاریخ شمسی، مهر زمانی، مجموع، تعداد اقلام)
  3) INSERT اقلام با اسنپ‌شات نام/قیمت
COMMIT          ← پس از این لحظه سفارش قطعاً ذخیره شده است
  4) رندر فاکتور → ارسال به چاپگر → UPDATE print_status/attempts
```

اگر هر گام ۱ تا ۳ شکست بخورد، کل تراکنش Rollback می‌شود (سفارش ناقص هرگز ذخیره نمی‌شود)؛ اگر گام ۴ شکست بخورد، سفارش حفظ می‌شود و فقط `print_status='failed'` ثبت می‌گردد.

## حفاظت در برابر خاموشی ناگهانی

- `synchronous=FULL`: هر COMMIT قبل از ادامه، روی دیسک فلاش می‌شود.
- `WAL`: پس از قطع برق، پایگاه‌داده با بازگویی WAL به آخرین تراکنش کامل برمی‌گردد — سفارش نیمه‌ثبت وجود ندارد.
- فایل‌های جانبی `fastro.db-wal` / `fastro.db-shm` موقتی‌اند و با بستن سالم برنامه checkpoint و حذف می‌شوند (بکاپ‌گیری هم قبل از کپی checkpoint می‌کند).
