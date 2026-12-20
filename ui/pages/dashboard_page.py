"""Canlı görüntü, işlem durumu ve hızlı erişim."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QVBoxLayout, QWidget,
)

from core.config_manager import Settings
from core.gesture_classifier import TITLES
from core.hand_tracker import EDGES
from core.vision_worker import Sample
from ui.styles import INK, MINT, MUTED, Switch, button, icon, label, panel, row, symbol


def meter(name: str = "") -> QProgressBar:
    out = QProgressBar()
    out.setObjectName(name)
    out.setTextVisible(False)
    out.setRange(0, 100)
    out.setValue(0)
    return out


class Preview(QLabel):
    """En-boy oranı korunan kamera QLabel'i. Çizim yalnızca GUI iş parçacığında."""
    def __init__(self, mini: bool = False) -> None:
        super().__init__()
        self.mini = mini
        self.image = QImage()
        self.toast = ""
        self.expire = QTimer(self)
        self.expire.setSingleShot(True)
        self.expire.timeout.connect(self._clear_toast)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        if mini:
            self.setFixedSize(144, 90)
        else:
            self.setMinimumSize(300, 240)

    def set_image(self, image: QImage) -> None:
        self.image = image
        self.update()

    @Slot(str)
    def message(self, text: str) -> None:
        self.toast = text
        self.expire.start(1550)
        self.update()

    def _clear_toast(self) -> None:
        self.toast = ""
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 12, 12)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#080e15"))
        if not self.image.isNull():
            scale = min(w / self.image.width(), h / self.image.height())
            iw, ih = self.image.width() * scale, self.image.height() * scale
            p.drawImage(QRectF((w - iw) / 2, (h - ih) / 2, iw, ih), self.image)
        else:
            self._idle(p, w, h)
        if self.toast and not self.mini:
            font = p.font()
            font.setPixelSize(14)
            font.setBold(True)
            p.setFont(font)
            width = min(w - 16, p.fontMetrics().horizontalAdvance(self.toast) + 40)
            rect = QRectF((w - width) / 2, h - 56, width, 36)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#59e6be"))
            p.drawRoundedRect(rect, 12, 12)
            p.setPen(QColor(INK))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.toast)
        p.end()

    def _idle(self, p: QPainter, w: int, h: int) -> None:
        cx, cy = w / 2, h / 2 - (0 if self.mini else 35)
        radius = min(w * 0.30, h * 0.29, 123)
        glow = QRadialGradient(QPointF(cx, cy), radius * 2.6)
        glow.setColorAt(0, QColor("#123736"))
        glow.setColorAt(1, QColor("#0b121d"))
        p.fillRect(self.rect(), glow)
        p.setPen(QPen(QColor("#213341"), 1.6))
        for x in range(12, w, 23):
            for y in range(12, h, 23):
                p.drawPoint(x, y)
        p.save()
        p.translate(cx, cy)
        p.scale(radius / 100, radius / 100)
        for r in (93, 106):
            p.setPen(QPen(QColor("#214546"), 1))
            p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(QPen(QColor("#498e83"), 2))
        for i in range(4):
            p.drawLine(-95, -76, -95, -95)
            p.drawLine(-95, -95, -76, -95)
            p.rotate(90)
        coords = [(3, 72), (-23, 54), (-41, 33), (-57, 16), (-70, 1),
                  (-24, 4), (-28, -27), (-31, -46), (-34, -62),
                  (-3, -3), (-3, -37), (-3, -59), (-3, -77),
                  (17, 0), (21, -31), (24, -50), (26, -65),
                  (37, 10), (45, -13), (49, -28), (53, -39)]
        points = [QPointF(*pt) for pt in coords]
        for i, j in EDGES:
            p.setPen(QPen(QColor("#307d76"), 2.5))
            p.drawLine(points[i], points[j])
        for i, pt in enumerate(points):
            p.setPen(QPen(QColor("#91ffe1" if i in (4, 8, 12, 16, 20) else MINT), 1.8))
            p.setBrush(QColor("#153e3e"))
            p.drawEllipse(pt, 3.4, 3.4)
        p.restore()
        if not self.mini:
            font = p.font()
            for off, size, bold, color, text in [
                (15, 18, True, "#e9f4fb", "Kamera kapalı"),
                (43, 13, False, MUTED, "Başlamak için kamerayı açın."),
            ]:
                font.setPixelSize(size)
                font.setBold(bold)
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(QRectF(0, cy + radius + off, w, 26), Qt.AlignmentFlag.AlignCenter, text)


class DashboardPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(14)
        camera, view = panel(13, 15)
        self.mode = label("Beklemede", "tag")
        self.mode.setFixedHeight(30)
        self.resolution = label("", "sub")
        view.addLayout(row(symbol("camera"), label("Kamera görüntüsü", "heading"),
                           1, self.resolution, self.mode))
        self.preview = Preview()
        view.addWidget(self.preview, 1)
        self.fist_hint = label("Kilitlemek için yumruğunu 1,2 sn tut.", "sub", True)
        self.fist = meter("lockbar")
        self.fist.setFixedWidth(105)
        footer = row(symbol("lock", MUTED, 16), self.fist_hint, self.fist)
        footer.setStretch(1, 1)
        view.addLayout(footer)
        left.addWidget(camera, 1)
        tip, tips = panel(5, 15)
        self.guide = button("Rehbere git", "arrow", "ghost")
        tips.addLayout(row(symbol("bulb"), label("İlk deneme", "heading"), 1, self.guide))
        tips.addWidget(label("Pratik modunda hareketleri fareyi oynatmadan deneyebilirsin.", "sub", True))
        self.tip = tip
        left.addWidget(tip)
        layout.addLayout(left, 1)

        right = QWidget()
        right.setFixedWidth(285)
        stack = QVBoxLayout(right)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(12)
        self.start = button("Kamerayı Başlat", "play", "main", INK)
        self.lock = button("Sistemi Kilitle", "lock")
        for btn in (self.start, self.lock):
            btn.setMinimumHeight(45)
            stack.addWidget(btn)
        stats, info = panel(12, 16)
        info.addWidget(label("CANLI VERİLER", "caption"))
        grid = QGridLayout()
        grid.setVerticalSpacing(10)
        self.stats: dict[str, QLabel] = {}
        for i, (key, title, pict) in enumerate([
                ("mode", "Aktif mod", "cursor"), ("fps", "FPS", "pulse"),
                ("hand", "Algılanan el", "hand"), ("lock", "Kilit", "lock")]):
            grid.addWidget(symbol(pict, MUTED, 16), i, 0)
            grid.addWidget(label(title, "sub"), i, 1)
            self.stats[key] = label("—", "mint" if i == 0 else "")
            self.stats[key].setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(self.stats[key], i, 2)
        grid.setColumnStretch(2, 1)
        info.addLayout(grid)
        line = QFrame()
        line.setObjectName("line")
        info.addWidget(line)
        self.volume = label("—", "mint")
        self.volume_bar = meter()
        info.addLayout(row(symbol("volume", MUTED, 16), label("Sistem sesi", "sub"), 1, self.volume))
        info.addWidget(self.volume_bar)
        stack.addWidget(stats)
        toggles, options = panel(10, 16)
        options.addWidget(label("HIZLI AYARLAR", "caption"))
        self.toggles: dict[str, Switch] = {}
        for key, text in [("skeleton", "İskeleti Göster"), ("hand", "Sadece Seçili El"),
                          ("minimize_to_tray", "Tepsiye Küçült")]:
            toggle = Switch(text)
            self.toggles[key] = toggle
            options.addLayout(row(label(text), 1, toggle))
        stack.addWidget(toggles)
        stack.addStretch()
        layout.addWidget(right)
        self.clear()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.tip.setVisible(self.height() >= 558)

    def clear(self) -> None:
        self.preview.set_image(QImage())
        self.mode.setText("Beklemede")
        self.resolution.clear()
        for key in ("mode", "fps", "hand"):
            self.stats[key].setText("—")
        self.volume.setText("—")
        self.volume_bar.setValue(0)
        self.fist.setValue(0)

    def sync(self, cfg: Settings, locked: bool, practice: bool) -> None:
        for key, toggle in self.toggles.items():
            toggle.blockSignals(True)
            toggle.setChecked(cfg.hand != "Both" if key == "hand" else getattr(cfg, key))
            toggle.blockSignals(False)
        side = "sağ" if cfg.preferred_hand == "Right" else "sol"
        self.toggles["hand"].setToolTip(f"Seçili el ({side}) • Ayarlardan değiştirilebilir")
        self.lock.setText("Kilidi Aç" if locked else "Sistemi Kilitle")
        self.lock.setIcon(icon("open" if locked else "lock"))
        self.stats["lock"].setText("Kilitli" if locked else "Açık")
        instruction = "Kilidi açmak" if locked else "Kilitlemek"
        hint = f"{instruction} için yumruğunu 1,2 sn tut."
        if practice:
            hint = "Pratik modu açık. Sistem komutları kapalı."
        elif not cfg.fist_lock:
            hint = "Yumrukla kilitleme kapalı."
        self.fist_hint.setText(hint)

    def show_sample(self, sample: Sample, locked: bool, practice: bool, paused: bool) -> None:
        self.preview.set_image(sample.image)
        intent = sample.intent
        name = TITLES[intent.gesture]
        if sample.waiting:
            name = "Elini çek"
        elif paused:
            name = "Duraklatıldı"
        elif locked and not practice:
            name = "Kilitli"
        elif intent.gesture == "volume" and practice:
            name = f"Ses  %{intent.amount}"
        self.mode.setText(name)
        self.resolution.setText(sample.size if self.width() > 925 else "")
        self.stats["mode"].setText(name)
        self.stats["fps"].setText(f"{sample.fps:.0f}")
        self.stats["hand"].setText({"Right": "Sağ", "Left": "Sol"}.get(sample.side, "—"))
        self.fist.setValue(round(100 * intent.progress))
        self.volume.setText("—" if sample.volume is None else f"%{sample.volume}")
        self.volume_bar.setValue(sample.volume or 0)
