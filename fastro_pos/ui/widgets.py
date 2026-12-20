"""Shared custom widgets."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFrame,
    QLabel,
    QLayout,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
)


class FlowLayout(QLayout):
    """Flow layout (Qt example, PySide6 port) — cards wrap to new lines."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 12) -> None:
        super().__init__(parent)
        self._items: list[QWidgetItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self._spacing = spacing

    def addItem(self, item: QWidgetItem) -> None:  # noqa: N802 (Qt naming)
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QWidgetItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QWidgetItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientations:  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y = effective.x(), effective.y()
        line_height = 0
        right = effective.right()

        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._spacing
            if next_x - self._spacing > right and line_height > 0:
                x = effective.x()
                y += line_height + self._spacing
                next_x = x + hint.width() + self._spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - effective.y() + margins.bottom()


def ask_confirm(parent: QWidget | None, title: str, text: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Question)
    yes = box.addButton("بله", QMessageBox.ButtonRole.YesRole)
    box.addButton("انصراف", QMessageBox.ButtonRole.NoRole)
    box.exec()
    return box.clickedButton() is yes


def show_error(parent: QWidget | None, text: str, title: str = "خطا") -> None:
    QMessageBox.critical(parent, title, text)


def show_info(parent: QWidget | None, text: str, title: str = "پیام") -> None:
    QMessageBox.information(parent, title, text)


def show_warning(parent: QWidget | None, text: str, title: str = "هشدار") -> None:
    QMessageBox.warning(parent, title, text)


class Toast(QFrame):
    """Non-blocking notification: floats over a page and auto-hides.

    Used for success confirmations that must not interrupt the order flow
    (no click required). Errors stay in modal dialogs — they must be
    acknowledged and remain trackable.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        self._label = QLabel(self)
        self._label.setWordWrap(True)
        layout.addWidget(self._label)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, seconds: int = 3500) -> None:
        self._label.setText(text)
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self._timer.start(seconds)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.move(max(8, (parent.width() - self.width()) // 2), 14)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        self._reposition()
        super().resizeEvent(event)


def dialog_buttons(
    parent: QWidget, ok_text: str, cancel_text: str = "انصراف"
) -> QDialogButtonBox:
    buttons = QDialogButtonBox(parent)
    save = QPushButton(ok_text, parent)
    save.setObjectName("Primary")
    buttons.addButton(save, QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.addButton(cancel_text, QDialogButtonBox.ButtonRole.RejectRole)
    return buttons


def policy(widget: QWidget, horizontal: QSizePolicy.Policy, vertical: QSizePolicy.Policy) -> None:
    widget.setSizePolicy(horizontal, vertical)


def set_table_placeholder(table: QTableWidget, message: str) -> None:
    """Replace an empty table's content with one muted, full-width message row."""
    table.clearSpans()
    table.setRowCount(0)
    if not message:
        return
    table.setRowCount(1)
    item = QTableWidgetItem(message)
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    table.setItem(0, 0, item)
    table.setSpan(0, 0, 1, table.columnCount())
