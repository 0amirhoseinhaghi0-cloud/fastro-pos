"""Settings page: receipt, printer, backup, autostart."""
from __future__ import annotations

from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..errors import BackupError, FastroError, RestoreError
from ..printing.printer_connection import list_windows_printers
from ..services.settings_service import (
    FONT_FAMILIES,
    FONT_FAMILY_LABELS,
    FONT_SCALE_LABELS,
    FONT_SCALES,
)
from .widgets import ask_confirm, show_error, show_info


class SettingsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self._context = context

        # The page stacks five cards; on short windows a plain layout would
        # crush the input rows until their text clips (reported bug), so the
        # whole content lives in a scroll area and keeps its natural size.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(12)

        # -- receipt section ---------------------------------------------------------
        receipt_box = self._section("تنظیمات فاکتور")
        form = QFormLayout()
        form.setSpacing(10)
        self._restaurant_name = QLineEdit()
        form.addRow("نام فست‌فود:", self._restaurant_name)
        self._phone = QLineEdit()
        self._phone.setPlaceholderText("مثال: ۰۹۱۲۳۴۵۶۷۸۹")
        form.addRow("شماره تلفن (روی فاکتور):", self._phone)
        self._address = QLineEdit()
        self._address.setPlaceholderText("مثال: تهران، خیابان ولی‌عصر، پلاک ۱۲")
        form.addRow("آدرس (روی فاکتور):", self._address)
        self._footer = QLineEdit()
        self._footer.setPlaceholderText("مثال: با تشکر از انتخاب شما")
        form.addRow("پیام پایانی فاکتور:", self._footer)
        self._font_scale = QComboBox()
        for scale in FONT_SCALES:
            self._font_scale.addItem(FONT_SCALE_LABELS[scale], scale)
        form.addRow("اندازه نوشته فاکتور:", self._font_scale)
        self._font_family = QComboBox()
        for family in FONT_FAMILIES:
            self._font_family.addItem(FONT_FAMILY_LABELS[family], family)
        form.addRow("فونت فاکتور:", self._font_family)
        receipt_box.layout().addLayout(form)
        root.addWidget(receipt_box)

        # -- printer section --------------------------------------------------------------
        printer_box = self._section("چاپگر")
        printer_layout = QFormLayout()
        printer_layout.setSpacing(10)
        self._printer = QComboBox()
        self._printer.setEditable(True)
        self._fill_printers()
        printer_layout.addRow("چاپگر:", self._printer)
        printer_buttons = QHBoxLayout()
        refresh_btn = QPushButton("نوسازی فهرست چاپگرها")
        refresh_btn.clicked.connect(self._fill_printers)
        test_btn = QPushButton("تست چاپگر")
        test_btn.clicked.connect(self._test_printer)
        printer_buttons.addWidget(refresh_btn)
        printer_buttons.addWidget(test_btn)
        printer_buttons.addStretch(1)
        printer_layout.addRow("", printer_buttons)
        printer_box.layout().addLayout(printer_layout)
        root.addWidget(printer_box)

        # -- backup section -----------------------------------------------------------------
        backup_box = self._section("پشتیبان‌گیری")
        backup_form = QFormLayout()
        backup_form.setSpacing(10)
        backup_dir_row = QHBoxLayout()
        self._backup_dir = QLineEdit()
        backup_dir_row.addWidget(self._backup_dir, 1)
        browse = QPushButton("انتخاب مسیر…")
        browse.clicked.connect(self._browse_backup_dir)
        backup_dir_row.addWidget(browse)
        backup_form.addRow("مسیر ذخیره نسخه‌ها:", backup_dir_row)
        self._auto_backup = QCheckBox("تهیه خودکار نسخه پشتیبان روزانه (هنگام شروع برنامه)")
        backup_form.addRow("", self._auto_backup)
        self._keep_count = QSpinBox()
        self._keep_count.setRange(1, 100)
        self._keep_count.setSuffix(" نسخه آخر")
        backup_form.addRow("نگهداری نسخه‌ها:", self._keep_count)
        backup_buttons = QHBoxLayout()
        backup_now = QPushButton("تهیه نسخه پشتیبان الآن")
        backup_now.setObjectName("Primary")
        backup_now.clicked.connect(self._backup_now)
        restore_btn = QPushButton("بازیابی از فایل…")
        restore_btn.clicked.connect(self._restore)
        backup_buttons.addWidget(backup_now)
        backup_buttons.addWidget(restore_btn)
        backup_buttons.addStretch(1)
        backup_form.addRow("", backup_buttons)
        backup_box.layout().addLayout(backup_form)
        root.addWidget(backup_box)

        # -- autostart --------------------------------------------------------------------
        autostart_box = self._section("اجرای خودکار")
        self._autostart = QCheckBox("اجرای خودکار برنامه همراه با روشن‌شدن ویندوز")
        available = self._context.autostart.available()
        self._autostart.setEnabled(available)
        if not available:
            self._autostart.setText("اجرای خودکار فقط روی ویندوز فعال می‌شود")
        autostart_box.layout().addWidget(self._autostart)
        root.addWidget(autostart_box)

        save_btn = QPushButton("ذخیره تنظیمات")
        save_btn.setObjectName("Primary")
        save_btn.setMinimumHeight(44)
        save_btn.clicked.connect(self._save)
        root.addWidget(save_btn)
        root.addStretch(1)

        scroll.setWidget(inner)
        outer.addWidget(scroll)

        # Vazirmatn's glyph box is ~1.58x the nominal font size; give every
        # input the height it actually needs so text never clips vertically
        for field in (
            self._restaurant_name,
            self._phone,
            self._address,
            self._footer,
            self._font_scale,
            self._font_family,
            self._printer,
            self._keep_count,
        ):
            needed = QFontMetrics(field.font()).height() + 16
            field.setMinimumHeight(max(field.minimumHeight(), needed))

        self._load()

    # -- helpers ------------------------------------------------------------------------

    @staticmethod
    def _section(title: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        heading = QLabel(title)
        heading.setObjectName("h1")
        layout.addWidget(heading)
        return frame

    def _load(self) -> None:
        settings = self._context.settings
        self._restaurant_name.setText(settings.restaurant_name())
        self._phone.setText(settings.contact_phone())
        self._address.setText(settings.contact_address())
        self._footer.setText(settings.receipt_footer())
        index = self._font_scale.findData(settings.receipt_font_scale())
        self._font_scale.setCurrentIndex(max(0, index))
        family_index = self._font_family.findData(settings.receipt_font())
        self._font_family.setCurrentIndex(max(0, family_index))
        current_printer = settings.printer_name()
        if current_printer:
            self._printer.setCurrentText(current_printer)
        self._backup_dir.setText(settings.backup_dir())
        self._auto_backup.setChecked(settings.auto_backup_enabled())
        self._keep_count.setValue(settings.backup_keep_count())
        try:
            self._autostart.setChecked(self._context.autostart.is_enabled())
        except Exception:
            self._autostart.setChecked(False)

    def _fill_printers(self) -> None:
        current = self._printer.currentText()
        self._printer.clear()
        printers = list_windows_printers()
        self._printer.addItems(printers)
        if current:
            self._printer.setCurrentText(current)

    # -- actions ---------------------------------------------------------------------------

    def _browse_backup_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "انتخاب مسیر ذخیره نسخه‌های پشتیبان")
        if path:
            self._backup_dir.setText(path)

    def _collect(self) -> dict:
        return {
            "restaurant_name": self._restaurant_name.text(),
            "contact_phone": self._phone.text(),
            "contact_address": self._address.text(),
            "receipt_footer": self._footer.text(),
            "receipt_font_scale": self._font_scale.currentData(),
            "receipt_font": self._font_family.currentData(),
            "printer_name": self._printer.currentText(),
            "backup_dir": self._backup_dir.text(),
            "auto_backup_enabled": self._auto_backup.isChecked(),
            "backup_keep_count": self._keep_count.value(),
        }

    def _save(self) -> None:
        data = self._collect()
        try:
            self._context.settings.save_settings(**data)
        except FastroError as exc:
            show_error(self, str(exc))
            return
        try:
            if self._context.autostart.available():
                if self._autostart.isChecked():
                    self._context.autostart.enable()
                else:
                    self._context.autostart.disable()
        except Exception as exc:  # registry issues must not block saving
            show_error(self, f"ذخیره اجرای خودکار ناموفق بود: {exc}")
            return
        show_info(self, "تنظیمات ذخیره شد.", title="تنظیمات")
        if hasattr(self.window(), "update_title"):
            self.window().update_title()

    def _test_printer(self) -> None:
        printer_name = self._printer.currentText().strip()
        if not printer_name:
            show_error(self, "ابتدا چاپگر را انتخاب کنید (و ذخیره کنید).")
            return
        try:
            self._context.printing.print_test(printer_name)
        except FastroError as exc:
            show_error(self, f"تست چاپ ناموفق بود:\n{exc}", title="تست چاپگر")
            return
        show_info(self, "دستور تست چاپ ارسال شد؛ برگه تست را روی چاپگر بررسی کنید.", title="تست چاپگر")

    def _backup_now(self) -> None:
        try:
            self._context.settings.save_settings(**self._collect())
        except FastroError:
            pass  # settings errors are shown by _save; backup uses the path field as-is
        try:
            path = self._context.backup.create_backup(
                dest_dir=self._backup_dir.text().strip() or None
            )
        except BackupError as exc:
            show_error(self, str(exc), title="پشتیبان‌گیری")
            return
        show_info(self, f"نسخه پشتیبان ساخته شد:\n{path}", title="پشتیبان‌گیری")

    def _restore(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "انتخاب فایل نسخه پشتیبان", "", "نسخه پشتیبان (*.db)"
        )
        if not path:
            return
        try:
            self._context.backup.verify_backup_file(path)
        except RestoreError as exc:
            show_error(self, f"فایل پشتیبان معتبر نیست:\n{exc}", title="بازیابی")
            return
        if not ask_confirm(
            self, "بازیابی نسخه پشتیبان",
            "هشدار: با بازیابی، همه داده‌های فعلی (سفارش‌ها، محصولات و تنظیمات) با محتوای فایل پشتیبان جایگزین می‌شود.\n\n"
            "پیش از ادامه، یک نسخه پشتیبان تازه تهیه کنید.\n\nآیا ادامه می‌دهید؟",
        ):
            return
        try:
            self._context.backup.restore_backup(path)
        except RestoreError as exc:
            show_error(self, f"بازیابی ناموفق بود:\n{exc}", title="بازیابی")
            return
        show_info(
            self,
            "بازیابی با موفقیت انجام شد. برنامه اکنون به‌صورت خودکار مجدداً راه‌اندازی می‌شود.",
            title="بازیابی",
        )
        from PySide6.QtWidgets import QApplication
        from ..config.constants import RESTART_EXIT_CODE

        QApplication.exit(RESTART_EXIT_CODE)
