"""Filtrelenebilen hareket rehberi ve komutsuz canlı pratik."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtWidgets import QGridLayout, QScrollArea, QVBoxLayout, QWidget

from core.config_manager import Settings
from core.gesture_classifier import TITLES, Intent
from ui.pages.dashboard_page import Preview, meter
from ui.styles import MINT, MUTED, Switch, button, label, panel, row, symbol

CATEGORIES = ("Tümü", "Temel Mouse", "Ses ve Kaydırma", "YouTube / Spotify", "Güvenlik ve Kilit")
CARDS = [
    ("move", 1, "İmleci taşı", "Yalnızca işaret parmağını aç.", "Parmak ucunu iç çerçevede gezdir."),
    ("left", 1, "Sol tık", "Başparmak ve işaret uçlarını kısa süre birleştir, sonra ayır.",
     "Önce imleci hedefe götür. Parmaklar yaklaşınca imleç sabitlenir."),
    ("double", 1, "Çift tık", "Aynı hedefte iki kısa çimdik yap.", "İki bırakma arası en fazla {double} sn olsun."),
    ("drag", 1, "Sürükle ve bırak", "Çimdiği en az {drag} sn tut, sonra elini taşı.",
     "Bırakmak için parmak uçlarını ayır."),
    ("right", 1, "Sağ tık", "İşaret ve orta parmağını V şeklinde aç, uçlarını yaklaştır.",
     "Tekrar tıklamak için iki parmağı ayır."),
    ("volume", 2, "Sistem sesi", "İşaret ve serçe açıkken başparmağı işaret ucuna yaklaştır veya uzaklaştır.",
     "Aralık arttıkça ses yükselir. Windows gerektirir."),
    ("scroll", 2, "Sayfa kaydırma", "Dört parmağını açıp avucunu yukarı veya aşağı taşı.",
     "Elini durdurduğunda kaydırma da durur."),
    ("playpause", 3, "Oynat / Duraklat", "Dört parmağını kapat. Başparmağını yukarı kaldır.",
     "Yeni komut için pozu boz ve {cool} sn bekle."),
    ("nexttrack", 3, "Sonraki parça", "Dört parmağın kapalıyken başparmağını ekranda sağa yönelt.",
     "Sistem medya tuşunu etkin oynatıcı alır."),
    ("prevtrack", 3, "Önceki parça", "Dört parmağın kapalıyken başparmağını ekranda sola yönelt.",
     "Önizleme aynalıdır. Ekrandaki yönü izle."),
    ("lock", 4, "Kilitle / Kilidi aç", "Başparmağını gizle ve 1,2 sn tam yumruk yap.",
     "Yumruğu açıp tekrarla. Pratikte gerçek kilit değişmez."),
]
ALIASES = {"pinch": "left", "drop": "drag"}


class GuidePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.active = ""
        self.until = 0.0
        self.category = 0
        self._columns = 0
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(12)
        banner, banner_layout = panel(8, 12)
        self.preview = Preview(True)
        self.practice = Switch("Pratik Modunu Aç")
        self.practice_title = label("Pratik Modunu Aç", "heading")
        self.status = label("Kamera açılır. Fare, ses ve medya komutları gönderilmez.", "sub", True)
        self.progress = meter("lockbar")
        self.progress.hide()
        text = QVBoxLayout()
        text.setSpacing(5)
        text.addStretch()
        text.addLayout(row(self.practice_title, 1))
        text.addWidget(self.status)
        text.addWidget(self.progress)
        text.addStretch()
        top = row(self.preview, spacing=16)
        top.addLayout(text, 1)
        top.addWidget(self.practice)
        banner_layout.addLayout(top)
        page.addWidget(banner)
        self.filters = []
        filters = row(spacing=6)
        for i, name in enumerate(CATEGORIES):
            btn = button(name, name="filter")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, index=i: self.filter_by(index))
            filters.addWidget(btn)
            self.filters.append(btn)
        filters.addStretch()
        page.addLayout(filters)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(0, 0, 7, 0)
        inner.setSpacing(12)
        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        inner.addLayout(self.grid)
        self.cards = {}
        for key, _, title, _, _ in CARDS:
            frame, box = panel(9, 15)
            badge = label("Algılandı", "hot")
            badge.hide()
            box.addLayout(row(symbol("cursor" if key == "move" else key, MINT, 23), 1, badge))
            box.addWidget(label(title, "heading", True))
            detail = label("", wrap=True)
            note = label("", "sub", True)
            box.addWidget(detail)
            box.addWidget(note)
            box.addStretch()
            frame.setMinimumHeight(175)
            self.cards[key] = (frame, badge, detail, note)
        tips, lines = panel()
        lines.addLayout(row(symbol("bulb"), label("Hızlı ipuçları ve sorun giderme", "heading"), 1))
        lines.addWidget(label("Elinin tamamını kadraja al. Yaklaşık 50–80 cm mesafeden başla ve "
                              "ışığı önüne al. Titremede ölü bölgeyi artır, gecikmede beta değerini yükselt. "
                              "Yanlış hareketlerde kararlılık karelerini artır.", "sub", True))
        inner.addWidget(tips)
        inner.addStretch()
        self.scroll.setWidget(body)
        page.addWidget(self.scroll, 1)
        self.sync(Settings())
        self.filter_by(0)

    def sync(self, cfg: Settings) -> None:
        vals = {"double": f"{cfg.double_delay:.2f}", "drag": f"{cfg.drag_delay:.2f}",
                "cool": f"{cfg.media_cooldown:.1f}"}
        vals = {key: value.replace(".", ",") for key, value in vals.items()}
        for key, cat, _, detail, note in CARDS:
            on = {1: cfg.mouse, 2: getattr(cfg, key, True), 3: cfg.media, 4: cfg.fist_lock}[cat]
            _, _, desc, tip = self.cards[key]
            desc.setText(detail.format(**vals))
            tip.setText(note.format(**vals) if on else "Bu hareket ayarlardan kapatıldı.")

    def filter_by(self, index: int) -> None:
        self.category = index
        for i, btn in enumerate(self.filters):
            btn.setChecked(index == i)
        self._arrange()
        self.scroll.verticalScrollBar().setValue(0)

    def _arrange(self) -> None:
        self._columns = 3 if self.width() >= 850 else 2
        while self.grid.count():
            self.grid.takeAt(0)
        count = 0
        for key, category, *_ in CARDS:
            show = self.category in (0, category)
            frame = self.cards[key][0]
            frame.setVisible(show)
            if show:
                self.grid.addWidget(frame, count // self._columns, count % self._columns)
                count += 1
        for i in range(3):
            self.grid.setColumnStretch(i, int(i < self._columns))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._columns != (3 if self.width() >= 850 else 2):
            self._arrange()

    def _highlight(self, key: str) -> None:
        if key == self.active:
            return
        if key in self.cards and self.cards[key][0].isHidden() and self.isVisible():
            self.filter_by(0)
        for k in (self.active, key):
            if k in self.cards:
                frame, badge, *_ = self.cards[k]
                frame.setProperty("hot", k == key)
                badge.setVisible(k == key)
                frame.style().unpolish(frame)
                frame.style().polish(frame)
                frame.update()
        self.active = key
        if key in self.cards and self.isVisible() and not self.cards[key][0].isHidden():
            QTimer.singleShot(0, lambda: self.scroll.ensureWidgetVisible(self.cards[key][0], 4, 8))

    def set_practice(self, enabled: bool) -> None:
        self.practice.blockSignals(True)
        self.practice.setChecked(enabled)
        self.practice.blockSignals(False)
        self.practice_title.setText("Pratik modu açık" if enabled else "Pratik Modunu Aç")
        self.status.setText("Elini kameraya göster. Sistem komutları kapalı." if enabled else
                            "Kamera açılır. Fare, ses ve medya komutları gönderilmez.")
        self.progress.hide()
        self.until = 0.0
        self._highlight("")

    @Slot(str)
    def recognize(self, key: str) -> None:
        if self.practice.isChecked():
            self.until = time.monotonic() + 0.72
            self._highlight(ALIASES.get(key, key))
            self.status.setText(f"Algılandı  ·  {TITLES[key]}")

    def observe(self, intent: Intent, paused: bool) -> None:
        if not self.practice.isChecked():
            return
        self.progress.setVisible(intent.gesture == "lock")
        self.progress.setValue(round(intent.progress * 100))
        if paused:
            self.status.setText("Kontrol duraklatıldı. Devam etmek için duraklatmayı kaldır.")
            self._highlight("")
            return
        if time.monotonic() < self.until:
            return
        key = intent.gesture
        if key in ("pinch", "right") and not intent.action:
            self._highlight("")
            self.status.setText("Çimdikle ve bırak." if key == "pinch" else
                                "Sağ tık için iki parmağını ayırıp tekrar yaklaştır.")
            return
        self._highlight(ALIASES.get(key, key))
        desc = TITLES[key]
        if key == "volume":
            desc += f"  %{intent.amount}"
        if key == "scroll" and intent.amount:
            desc += "  ↑" if intent.amount > 0 else "  ↓"
        self.status.setText("Elini kameraya göster. Sistem komutları kapalı." if key == "idle"
                            else f"Algılandı  ·  {desc}")
