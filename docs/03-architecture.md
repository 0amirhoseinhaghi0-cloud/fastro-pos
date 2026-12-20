# معماری پروژه

## نمای کلی لایه‌ها

```
main.py ──▶ app.py (bootstrap)
                │
        ┌───────▼────────┐
        │   ui/ (PySide6) │  فقط نمایش + رویدادها؛ هیچ SQL و هیچ منطق تجاری
        └───────┬────────┘
                │ فراخوانی سرویس‌ها
        ┌───────▼─────────────────┐
        │ services/               │  قواعد تجاری، اعتبارسنجی، هماهنگی
        │  order / product /      │
        │  category / report /    │
        │  backup / print /       │
        │  settings               │
        └───────┬─────────────────┘
                │
        ┌───────▼──────────┐        ┌───────────────────────┐
        │ repositories/    │───────▶│ database/ (sqlite3)   │
        │ تنها محل SQL     │        │ WAL + FULL + FK +     │
        └──────────────────┘        │ migrations            │
                                    └───────────────────────┘
        ┌───────────────────────────────────────────────┐
        │ printing/  (رندر فاکتور → تصویر → ESC/POS)     │
        │ jalali.py   utils/   config/   errors.py      │
        └───────────────────────────────────────────────┘
```

**نقاط کلیدی طراحی**

- **Composition Root:** `context.py` همه وابستگی‌ها را می‌سازد و با سازنده (Constructor) تزریق می‌کند؛ هیچ Global State و Service Locator وجود ندارد. برای تست، `clock` قابل تزریق است (`OrderService(clock=...)`، `BackupService(clock=...)`).
- **UI هرگز به SQL وصل نیست:** صفحات فقط سرویس‌ها را صدا می‌زنند؛ مدل‌ها dataclass ساده هستند.
- **خطاها:** همه خطاهای قابل انتظار زیرکلاس `FastroError` با پیام فارسی هستند؛ لایه UI فقط `FastroError` را می‌گیرد و باکس نمایش می‌دهد — باگ‌های واقعی به‌صورت traceback به لاگ می‌روند.

## تصمیم‌های فنی و دلیل هرکدام

| موضوع | انتخاب | دلیل |
| --- | --- | --- |
| دسترسی دیتابیس | `sqlite3` استاندارد + الگوی Repository | به‌جای SQLAlchemy؛ وابستگی یک بسته کمتر برای بسته‌بندی آفلاین، کنترل کامل روی PRAGMAها و تراکنش‌ها، و SQL شفاف در یک لایه مشخص. الگوی Repository همان جداسازی لایه‌ای را می‌دهد و برای مقیاس یک صندوق فروش کافی و کم‌ریسک‌تر است. |
| شماره‌گذاری روزانه | جدول `daily_counters` + `BEGIN IMMEDIATE` درون همان تراکنش ثبت سفارش | اتمیک؛ ریست با تاریخ شمسی؛ بازگشت ساعت سیستم شماره تکراری نمی‌سازد (نتیجه از تست: ادامه شمارنده همان روز) و `UNIQUE(jalali_date, daily_number)` ضمانت نهایی است. |
| اسنپ‌شات قیمت | ستون‌های `product_name`، `unit_price`، `line_total` در `order_items` | فاکتورهای قدیمی هیچ‌وقت با تغییر قیمت/نام/حذف محصول تغییر نمی‌کنند؛ گزارش‌ها هم از همین اسنپ‌شات می‌خوانند. |
| چاپ فارسی | رندر کامل فاکتور به تصویر (Vazirmatn، ۱۱۵۲px) → کاهش به ۵۷۶ نقطه → بیت ۱ → `GS v 0` | پرینترهای ESC/POS شکل‌دهی عربی/فارسی ندارند؛ ارسال متن خام باعث حروف جدا می‌شود. تصویر ۱۰۰٪ مطمئن است. موتور شکل‌دهی: HarfBuzz/Raqm داخل Pillow (کیفیت بالا) با fallback به `arabic_reshaper`+`python-bidi` (هر دو Pure-Python و آفلاین). |
| اتصال چاپگر | `ctypes` روی `winspool.drv` با Datatype=RAW | بدون وابستگی pywin32؛ استریم ESC/POS بدون دستکاری درایور به پرینتر می‌رسد. سینک `file:` فقط برای تست/توسعه است. |
| دوام داده | WAL + `synchronous=FULL` + `busy_timeout` | سفارش ثبت‌شده حتی با قطع ناگهانی برق روی دیسک فلاش شده است؛ WAL بازگویی خودکار پس از کرش را انجام می‌دهد. |
| بکاپ | `sqlite3.Connection.backup()` | اسنپ‌شات سازگار حتی وسط تراکنش — برخلاف کپی خام فایل که با WAL ناسازگار و خطرناک است. |
| تاریخ شمسی | پیاده‌سازی مستقل `jalali.py` (الگوریتم jalaali-js) | بدون وابستگی خارجی؛ با تست لنگری و Round-trip روزانه ۱۹۹۶–۲۰۳۳ پوشش داده شده. |
| تاریخ در DB | رشته `YYYY-MM-DD` شمسی با صفر پیشین | مقایسه/فیلتر بازه‌ای با ترتیب لغوی دقیقاً درست است. |

## نقشه ماژول‌ها

```
fastro_pos/
├── app.py                  بوت‌استرپ Qt، بکاپ خودکار، حلقه ری‌استارت پس از بازیابی
├── context.py              Composition Root (DI)
├── errors.py               سلسله‌مراتب خطاها (پیام فارسی)
├── jalali.py               تبدیل Gregorian↔شمسی + اعتبارسنجی
├── config/
│   ├── constants.py        ثابت‌ها (پهنای چاپ ۵۷۶، دسته‌های پیش‌فرض، …)
│   └── paths.py            مسیر داده در LocalAppData / assets باندل‌شده
├── utils/
│   ├── formatting.py       ارقام فارسی، جداکننده هزارگان ریال
│   ├── clock.py            مهر زمانی
│   ├── logging_setup.py    لاگ چرخشی
│   └── autostart.py        کلید Run رجیستری (قابل تزریق برای تست)
├── database/
│   ├── connection.py       Database: PRAGMAها + transaction() با BEGIN IMMEDIATE
│   └── migrations.py       جدول schema_version + اجراکننده مهاجرت نسخه‌ای
├── models/                 dataclassهای دامنه + Enumها (بدون ORM)
├── repositories/           category / product / order / settings — تنها محل SQL
├── services/               قواعد تجاری + گزارش + بکاپ + چاپ
├── printing/
│   ├── receipt_data.py     مدل فاکتور
│   ├── shaping.py          دو موتور شکل‌دهی RTL
│   ├── receipt_renderer.py رندر ۸۰mm (۵۷۶ نقطه)
│   ├── escpos_encoder.py   GS v 0 + برش کاغذ
│   ├── printer_connection.py  Winspool RAW + سینک فایل
│   └── fonts.py            بارگذاری وزیرمتن
└── ui/                     theme.py (QSS)، icons.py، widgets.py، main_window.py
    و صفحات: order_view / products_view / history_view / reports_view / settings_view
    + دیالوگ‌ها: product_dialog / category_dialog / order_detail_dialog
```

## سیاست مهاجرت دیتابیس (برای نسخه‌های آینده)

1. در `database/migrations.py` یک ورودی جدید به `MIGRATIONS` اضافه کنید، مثلاً `2: "ALTER TABLE products ADD COLUMN cost INTEGER NOT NULL DEFAULT 0;"`.
2. هرگز اسکریپت نسخه قبلی را ویرایش نکنید؛ اجراکننده فقط نسخه‌های بالاتر از `schema_version` را داخل تراکنش اجرا می‌کند.
3. نسخه انتشار را در `config/constants.py` و `packaging/installer.iss` افزایش دهید.

## استانداردهای رعایت‌شده

Type hints کامل، Separation of Concerns، SRP، تزریق وابستگی، مدیریت استاندارد Exception، بدون کد تکراری معنادار، مدیریت صحیح منابع (بستن اتصال/فایل، checkpoint هنگام بستن)، بدون اتصال مستقیم UI به SQL، لاگ‌گیری برای عملیات چاپ و خطاها.
