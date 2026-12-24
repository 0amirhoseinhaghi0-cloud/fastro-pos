"""Visual theme: Vazirmatn font, RTL direction, modern POS stylesheet."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

# Palette — warm fast-food accent on a light, high-contrast surface
SIDEBAR_BG = "#23272F"
ACCENT = "#E23744"
ACCENT_DARK = "#B92B36"
BG = "#F2F4F8"
PANEL = "#FFFFFF"
INK = "#1E2530"
MUTED = "#667085"
LINE = "#E1E6EE"
OK = "#1D9E62"
DANGER = "#D64545"

_QSS_TEMPLATE = """
* { font-family: 'Vazirmatn'; }
QMainWindow, QDialog, QWidget { background: @BG@; color: @INK@; font-size: 10pt; }
QLabel { background: transparent; }
QFrame#Sidebar { background: @SIDEBAR@; }
QFrame#Sidebar QLabel { color: #C7CDD6; }
QLabel#AppTitle { color: white; font-size: 15pt; font-weight: bold; }
QListWidget#NavList { background: transparent; border: none; color: #C7CDD6; font-size: 11pt; outline: none; }
QListWidget#NavList::item { padding: 12px 14px; margin: 4px 8px; border-radius: 10px; }
QListWidget#NavList::item:selected { background: @ACCENT@; color: white; }
QListWidget#NavList::item:hover { background: #2E3440; }
QLabel#h1 { font-size: 15pt; font-weight: bold; color: @INK@; }
QLabel#muted { color: @MUTED@; }
QFrame#Card, QFrame#CartPanel { background: @PANEL@; border: 1px solid @LINE@; border-radius: 14px; }
QFrame#ProductCard { background: @PANEL@; border: 1px solid @LINE@; border-radius: 14px; }
QFrame#ProductCard:hover { border-color: #B9C2D0; }
QPushButton { background: @PANEL@; border: 1px solid @LINE@; border-radius: 10px; padding: 8px 16px; color: @INK@; }
QPushButton:hover { background: #F6F8FB; border-color: #C4CDDA; }
QPushButton:pressed { background: #EDF0F5; }
QPushButton:disabled { color: #A6ADBB; background: #F1F3F7; border-color: @LINE@; }
QPushButton#Primary { background: @ACCENT@; color: white; border: none; font-weight: bold; font-size: 12pt; }
QPushButton#Primary:hover { background: @ACCENT_DARK@; }
QPushButton#Primary:disabled { background: #F1B7BC; color: #FBE9EB; }
QPushButton#Danger { color: @DANGER@; border-color: #E7B7B7; }
QPushButton#Danger:hover { background: #FDECEC; }
QPushButton#StepBtn { padding: 2px 6px; font-size: 13pt; font-weight: bold; color: @ACCENT@; min-width: 0px; }
QPushButton#StepBtn:hover { background: #FDECEC; }
QPushButton#Chip { border-radius: 18px; padding: 7px 18px; }
QPushButton#Chip:checked { background: @ACCENT@; color: white; border-color: @ACCENT@; font-weight: bold; }
QLineEdit, QComboBox, QSpinBox { background: white; border: 1px solid @LINE@; border-radius: 8px; padding: 5px 10px; min-height: 34px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: @ACCENT@; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { background: #F1F3F7; color: #A6ADBB; }
QComboBox QAbstractItemView { background: white; color: @INK@; selection-background-color: #F0F3F8; selection-color: @INK@; border: 1px solid @LINE@; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: none; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 6px solid @MUTED@; margin: 0 6px; }
QTableWidget { background: white; border: 1px solid @LINE@; border-radius: 10px; gridline-color: @LINE@; }
QHeaderView::section { background: #F4F6FA; color: @INK@; border: none; border-bottom: 1px solid @LINE@; padding: 9px 8px; font-weight: bold; }
QTableWidget::item { padding: 6px; }
QTableWidget::item:selected { background: #FDE7E9; color: @INK@; }
QLabel#Badge { background: @ACCENT@; color: white; border-radius: 12px; min-width: 24px; max-height: 24px; padding: 1px; font-weight: bold; }
QLabel#OkLabel { color: @OK@; font-weight: bold; }
QLabel#VoidLabel { color: @DANGER@; font-weight: bold; }
QLabel#WarnLabel { color: #C77700; font-weight: bold; }
QLabel#TotalLabel { font-size: 14pt; font-weight: bold; color: @ACCENT_DARK@; }
QLabel#StatValue { font-size: 13pt; font-weight: bold; color: @INK@; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #C9D1DD; border-radius: 5px; min-height: 40px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #C9D1DD; border-radius: 5px; min-width: 40px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QTabWidget::pane { border: 1px solid @LINE@; border-radius: 10px; background: @PANEL@; }
QTabBar::tab { padding: 10px 20px; background: transparent; color: @MUTED@; }
QTabBar::tab:selected { color: @ACCENT@; font-weight: bold; border-bottom: 2px solid @ACCENT@; }
QCheckBox { spacing: 8px; }
QMessageBox { background: @PANEL@; }
QMessageBox QLabel { color: @INK@; }
QListWidget#CatList { background: white; border: 1px solid @LINE@; border-radius: 10px; }
QListWidget#CatList::item { padding: 10px; }
QListWidget#CatList::item:selected { background: #FDE7E9; color: @INK@; }
QFrame#Toast { background: @OK@; border: none; border-radius: 12px; }
QScrollArea { background: transparent; border: none; }
QFrame#Toast QLabel { background: transparent; color: white; font-weight: bold; font-size: 11pt; }
"""


def apply_theme(app: QApplication, asset_dir: Path) -> None:
    fonts_dir = asset_dir / "fonts"
    for ttf in fonts_dir.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(ttf))
    app.setFont(QFont("Vazirmatn", 10))
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyleSheet(_replace_tokens(_QSS_TEMPLATE))


def _replace_tokens(qss: str) -> str:
    tokens = {
        "@SIDEBAR@": SIDEBAR_BG,
        "@ACCENT@": ACCENT,
        "@ACCENT_DARK@": ACCENT_DARK,
        "@BG@": BG,
        "@PANEL@": PANEL,
        "@INK@": INK,
        "@MUTED@": MUTED,
        "@LINE@": LINE,
        "@OK@": OK,
        "@DANGER@": DANGER,
    }
    for token, value in tokens.items():
        qss = qss.replace(token, value)
    return qss
