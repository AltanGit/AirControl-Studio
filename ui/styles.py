"""Koyu tema, çizgi simgeleri ve ortak Qt bileşenleri."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

MINT = "#59e6be"
MUTED = "#95a9bc"
INK = "#091914"
TEXT = "#edf4fa"

PATHS = {
    "logo": "M4 18 11 4 Q12 2 13 4 L20 18 M7 13 H14 L17 20 M4 20 H9",
    "live": "M3 9 V5 Q3 3 5 3 H9 M15 3 H19 Q21 3 21 5 V9 M21 15 V19 Q21 21 19 21 H15 M9 21 H5 Q3 21 3 19 V15 M8 12 A4 4 0 1 0 16 12 A4 4 0 1 0 8 12",
    "book": "M12 6 Q8 3 2 5 V19 Q8 17 12 20 Q16 17 22 19 V5 Q16 3 12 6 V20",
    "settings": "M3 6 H8 M12 6 H21 M3 12 H14 M18 12 H21 M3 18 H6 M10 18 H21 M8 4 V8 H12 V4 Z M14 10 V14 H18 V10 Z M6 16 V20 H10 V16 Z",
    "camera": "M3 6 H15 V18 H3 Z M15 10 L21 7 V17 L15 14 Z",
    "stop": "M6 6 H18 V18 H6 Z", "play": "M7 4 L20 12 L7 20 Z",
    "lock": "M5 10 H19 V21 H5 Z M8 10 V7 A4 4 0 0 1 16 7 V10 M12 14 V17",
    "open": "M5 10 H19 V21 H5 Z M8 10 V7 A4 4 0 0 1 16 7 M12 14 V17",
    "volume": "M3 9 H7 L12 5 V19 L7 15 H3 Z M16 9 Q19 12 16 15 M19 6 Q25 12 19 18",
    "tray": "M3 4 H21 V15 H3 Z M9 20 H15 M12 15 V20",
    "pause": "M8 5 V19 M16 5 V19",
    "exit": "M12 3 V12 M6 6 A9 9 0 1 0 18 6",
    "hand": "M6 12 V6 A1.6 1.6 0 0 1 9.2 6 V11 V3.8 A1.6 1.6 0 0 1 12.4 3.8 V11 V5 A1.6 1.6 0 0 1 15.6 5 V12 V8 A1.6 1.6 0 0 1 18.8 8 V15 Q18 22 12 22 Q8 22 6 19 L2 13 Q1 10 4 11 L6 13",
    "pulse": "M2 12 H7 L10 4 L14 20 L17 12 H22",
    "cursor": "M4 3 L20 11 L13 13 L10 20 Z M13 13 L20 20",
    "left": "M5 12 V9 A7 7 0 0 1 19 9 V15 A7 7 0 0 1 5 15 Z M5 10 H19 M12 2 V10 M9 6 V7",
    "right": "M5 12 V9 A7 7 0 0 1 19 9 V15 A7 7 0 0 1 5 15 Z M5 10 H19 M12 2 V10 M15 6 V7",
    "double": "M3 6 Q7 2 10 6 Q12 8 4 15 H11 M14 8 L21 15 M21 8 L14 15",
    "drag": "M12 2 V22 M2 12 H22 M8 6 L12 2 L16 6 M8 18 L12 22 L16 18 M6 8 L2 12 L6 16 M18 8 L22 12 L18 16",
    "scroll": "M12 3 V21 M7 8 L12 3 L17 8 M7 16 L12 21 L17 16",
    "playpause": "M3 6 L11 12 L3 18 Z M15 6 V18 M20 6 V18",
    "nexttrack": "M4 5 L16 12 L4 19 Z M19 5 V19", "prevtrack": "M20 5 L8 12 L20 19 Z M5 5 V19",
    "arrow": "M4 12 H20 M14 6 L20 12 L14 18",
    "refresh": "M21 10 A9 9 0 1 0 20 16 M21 4 V10 H15",
    "save": "M4 4 H17 L21 8 V21 H4 Z M8 4 V10 H16 V4 M8 21 V15 H16 V21",
    "bulb": "M9 18 H15 M10 21 H14 M9 15 C9 12 5 12 5 8 A7 7 0 0 1 19 8 C19 12 15 12 15 15 Z",
    "close": "M6 6 L18 18 M18 6 L6 18",
}


def icon(key: str, color: str = MUTED, size: int = 20) -> QIcon:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{PATHS[key]}" stroke="{color}" stroke-width="1.8" fill="none" '
           'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    out = QLabel(text)
    out.setObjectName(name)
    out.setWordWrap(wrap)
    out.setTextFormat(Qt.TextFormat.PlainText)
    return out


def symbol(key: str, color: str = MINT, size: int = 18) -> QLabel:
    out = label("")
    out.setFixedSize(size, size)
    out.setPixmap(icon(key, color, size).pixmap(size, size))
    return out


def button(text: str, key: str = "", name: str = "", color: str = TEXT) -> QPushButton:
    out = QPushButton(text)
    out.setObjectName(name)
    if key:
        out.setIcon(icon(key, color))
        out.setIconSize(QSize(18, 18))
    out.setCursor(Qt.CursorShape.PointingHandCursor)
    return out


def panel(spacing: int = 12, padding: int = 18) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(padding, padding, padding, padding)
    box.setSpacing(spacing)
    return frame, box


def row(*items: QWidget | int, spacing: int = 9) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for item in items:
        if isinstance(item, int):
            layout.addStretch(item)
        else:
            layout.addWidget(item)
    return layout


class Switch(QCheckBox):
    def __init__(self, name: str) -> None:
        super().__init__()
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.setFixedSize(40, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if self.hasFocus():
            p.setBrush(QColor("#87b8fc"))
            p.drawRoundedRect(0, 0, 40, 24, 12, 12)
        p.setBrush(QColor(MINT if self.isChecked() else "#374659"))
        p.drawRoundedRect(2, 2, 36, 20, 10, 10)
        p.setBrush(QColor(INK if self.isChecked() else "#d6e0ec"))
        p.drawEllipse(21 if self.isChecked() else 5, 5, 14, 14)
        p.end()


QSS = """
* {font-family:"Segoe UI","Noto Sans","Arial";font-size:13px;color:#e7eef6;outline:0;}
QWidget {background:transparent;}
QMainWindow, QWidget#root, QScrollArea, QScrollArea > QWidget > QWidget {background:#0b1018;}
QFrame#sidebar {background:#101620;border-right:1px solid #222d3b;}
QFrame#card {background:#131c28;border:1px solid #253143;border-radius:15px;}
QFrame#card[hot="true"] {background:#122e2d;border:2px solid #59e6be;}
QFrame#line {background:#263445;max-height:1px;min-height:1px;}
QLabel#title {font-size:24px;font-weight:700;color:#f6f9ff;}
QLabel#brand {font-size:21px;font-weight:700;letter-spacing:-0.6px;}
QLabel#sub {font-size:13px;color:#93a6bd;}
QLabel#caption {font-size:11px;color:#90a5bd;font-weight:600;letter-spacing:1px;}
QLabel#mint {color:#59e6be;font-weight:600;}
QLabel#heading {font-size:15px;font-weight:600;color:#f0f5fb;}
QLabel#value {font-size:18px;font-weight:600;}
QLabel#signature {color:#b0c2d8;font-size:12px;}
QLabel#pill,QLabel#tag {border-radius:10px;background:#203043;color:#bacee3;font-weight:600;padding:6px 10px;font-size:12px;}
QLabel#tag {background:#173836;color:#68efc6;}
QLabel#hot {font-size:11px;color:#0c241c;background:#59e6be;border-radius:8px;font-weight:700;padding:4px 7px;}
QFrame#alert {border:1px solid #675234;border-radius:10px;background:#302719;}
QLabel#warning {color:#ffd68c;}
QPushButton {background:#1c2838;border:1px solid #304056;border-radius:10px;font-weight:600;padding:9px 13px;}
QPushButton:hover {background:#25374b;border-color:#49647d;}
QPushButton:pressed {background:#2b4654;}
QPushButton#main {background:#59e6be;color:#081e18;border:1px solid #59e6be;}
QPushButton#main:hover {background:#7defce;}
QPushButton#nav,QPushButton#ghost {background:transparent;color:#abbdd1;text-align:left;border:1px solid transparent;padding:12px;}
QPushButton#ghost {padding:7px 9px;}
QPushButton#nav:hover,QPushButton#ghost:hover {background:#1c2737;color:#edf4fa;}
QPushButton#nav:checked,QPushButton#filter:checked {background:#173633;color:#68efc6;border:1px solid #23544a;}
QPushButton#filter {color:#a7b8ce;font-size:12px;padding:7px 11px;}
QPushButton#stop {background:#3a242e;color:#ffabb9;border-color:#643142;}
QPushButton:disabled,QPushButton#main:disabled {background:#1a2532;color:#76869a;border-color:#243144;}
QPushButton:focus,QComboBox:focus {border:1px solid #6b94cc;}
QProgressBar {border:none;background:#2a3849;border-radius:3px;max-height:6px;min-height:6px;}
QProgressBar::chunk {background:#59e6be;border-radius:3px;}
QProgressBar#lockbar::chunk {background:#ffc361;}
QComboBox {padding:8px 11px;background:#0e1622;border:1px solid #2d3c50;border-radius:8px;}
QComboBox::drop-down {border:none;width:22px;}
QComboBox QAbstractItemView,QMenu {background:#192534;selection-background-color:#214841;color:#e7eef6;padding:5px;border:1px solid #344758;}
QMenu::item {padding:8px 18px;border-radius:5px;}
QMenu::item:selected {background:#214841;}
QSlider::groove:horizontal {height:5px;background:#314156;border-radius:2px;}
QSlider::sub-page:horizontal {background:#50d8b2;border-radius:2px;}
QSlider::handle:horizontal {width:15px;margin:-5px 0;background:#c6fff0;border-radius:7px;}
QSlider {min-height:20px;}
QScrollArea {border:none;}
QScrollBar:vertical {background:#101722;width:7px;}
QScrollBar::handle:vertical {background:#35475c;min-height:35px;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QToolTip {background:#1d2939;color:#f1f6fa;border:1px solid #3c5169;padding:6px;}
"""
