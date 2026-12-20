"""Kalibrasyon ve aygıt seçimi. Tüm değişiklikler tek bir doğrulama yolundan geçer."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QScrollArea, QSlider, QVBoxLayout, QWidget

from core.config_manager import HANDS, RANGES, RESOLUTIONS, Settings
from ui.styles import INK, Switch, button, label, panel, row, symbol

SLIDERS = [
    ("margin", "Çerçeve kenar boşluğu", "Değeri artırmak ekranın tamamına daha az hareketle ulaşmanı sağlar."),
    ("min_cutoff", "One Euro · Min. kesim", "Düşük değer yavaş hareketlerde titremeyi azaltır."),
    ("beta", "One Euro · Beta", "Yüksek değer hızlı hareketlere tepkiyi artırır."),
    ("deadzone", "İmleç ölü bölgesi", "Bu piksel mesafesinin altındaki imleç hareketleri yok sayılır."),
    ("debounce", "Mod kararlılığı", "Mod değişimi için gereken ardışık kare sayısı."),
    ("pinch", "Çimdik eşiği", "El ölçeğine göre temas mesafesi. Bırakma eşiği bu değerden 0,08 fazladır."),
    ("drag_delay", "Sürükleme beklemesi", "Çimdiği bu süre kadar tuttuğunda sürükleme başlar."),
    ("double_delay", "Çift tık aralığı", "Sisteminin çift tık süresini aşmayacak bir değer seç."),
    ("scroll_speed", "Kaydırma hızı", "Bir el boyu dikey hareket başına kaydırma adımı."),
    ("media_cooldown", "Medya beklemesi", "İki medya komutu arasındaki en kısa süre."),
]


class SettingsPage(QWidget):
    changed = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self.syncing = False
        self.sliders = {}
        self.switches = {}
        self.selectors = {}
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        contents = QVBoxLayout(body)
        contents.setContentsMargins(0, 0, 7, 0)
        contents.setSpacing(14)
        hardware, box = panel()
        box.addLayout(row(symbol("camera"), label("Kamera ve el seçimi", "heading"), 1))
        fields = QGridLayout()
        for i, (key, name, values) in enumerate([
            ("cam_index", "Kamera", [(f"Kamera {n}", n) for n in range(6)]),
            ("resolution", "İstenen çözünürlük", [(s.replace("x", " × "), s) for s in RESOLUTIONS]),
            ("hand", "Hâkim el", [(value, code) for code, value in HANDS.items()]),
        ]):
            combo = QComboBox()
            combo.setAccessibleName(name)
            for title, value in values:
                combo.addItem(title, value)
            combo.currentIndexChanged.connect(lambda idx, k=key, c=combo: self._emit(k, c.currentData()))
            fields.addWidget(label(name, "sub"), 0, i)
            fields.addWidget(combo, 1, i)
            fields.setColumnStretch(i, 1)
            self.selectors[key] = combo
        self.scan = button("Tara", "refresh")
        fields.addWidget(self.scan, 1, 3)
        box.addLayout(fields)
        self.scan_info = label("Tarama için kamerayı durdur. Aygıt veya çözünürlük değişince akış yeniden başlar.", "sub", True)
        box.addWidget(self.scan_info)
        contents.addWidget(hardware)
        columns = QHBoxLayout()
        columns.setSpacing(14)
        for title, pict, group in [("İmleç ve filtre", "cursor", SLIDERS[:5]),
                                   ("Hareket eşikleri", "settings", SLIDERS[5:])]:
            card, controls = panel(7)
            controls.addLayout(row(symbol(pict), label(title, "heading"), 1))
            controls.addSpacing(4)
            for key, name, hint in group:
                lo, hi, step = RANGES[key]
                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setRange(0, round((hi - lo) / step))
                slider.setAccessibleName(name)
                slider.setToolTip(hint)
                slider.valueChanged.connect(lambda index, k=key: self._slide(k, index))
                value = label("", "mint")
                title_label = label(name)
                title_label.setToolTip(hint)
                controls.addLayout(row(title_label, 1, value))
                controls.addWidget(slider)
                self.sliders[key] = (slider, value)
            columns.addWidget(card, 1)
        contents.addLayout(columns)
        modes, modes_box = panel()
        modes_box.addLayout(row(symbol("hand"), label("Etkin hareketler", "heading"), 1))
        toggles = QGridLayout()
        toggles.setHorizontalSpacing(26)
        toggles.setVerticalSpacing(12)
        for i, (key, name) in enumerate([("mouse", "Fare ve tık"), ("volume", "Ses"),
                                         ("scroll", "Kaydırma"), ("media", "Medya"),
                                         ("fist_lock", "Yumruk kilidi")]):
            switch = Switch(name)
            switch.toggled.connect(lambda on, k=key: self._emit(k, on))
            toggles.addLayout(row(label(name), 1, switch), i // 3, i % 3)
            self.switches[key] = switch
        modes_box.addLayout(toggles)
        contents.addWidget(modes)
        contents.addStretch()
        scroll.setWidget(body)
        page.addWidget(scroll, 1)
        self.reset = button("Varsayılanlara Sıfırla", "refresh")
        self.save = button("Ayarları Kaydet", "save", "main", INK)
        self.feedback = label("Değişiklikler anında uygulanır.", "sub", True)
        page.addLayout(row(self.feedback, 1, self.reset, self.save))
        self.sync(Settings())

    def _emit(self, key: str, value: Any) -> None:
        if not self.syncing and value is not None:
            self.changed.emit(key, value)

    def _slide(self, key: str, index: int) -> None:
        lo, _, step = RANGES[key]
        value = round(lo + index * step, 2)
        units = {"margin": "%", "min_cutoff": " Hz", "deadzone": " px",
                 "debounce": " kare", "drag_delay": " sn", "double_delay": " sn",
                 "media_cooldown": " sn"}
        number = round(value * 100) if key == "margin" else value
        self.sliders[key][1].setText(f"%{number}" if key == "margin" else
                                    str(number).replace(".", ",") + units.get(key, ""))
        self._emit(key, value)

    def sync(self, cfg: Settings) -> None:
        self.syncing = True
        try:
            for key, combo in self.selectors.items():
                value = getattr(cfg, key)
                if combo.findData(value) < 0:
                    combo.addItem(f"Kamera {value}", value)
                combo.setCurrentIndex(combo.findData(value))
            for key, (slider, _) in self.sliders.items():
                lo, _, step = RANGES[key]
                pos = round((getattr(cfg, key) - lo) / step)
                slider.setValue(pos)
                self._slide(key, pos)
            for key, switch in self.switches.items():
                switch.setChecked(getattr(cfg, key))
        finally:
            self.syncing = False

    @Slot(list)
    def list_cameras(self, found: list[int]) -> None:
        combo = self.selectors["cam_index"]
        for idx in range(combo.count()):
            number = combo.itemData(idx)
            suffix = "  •  bağlı" if number in found else ""
            combo.setItemText(idx, f"Kamera {number}{suffix}")
        self.scan_info.setText("Bulunan kamera numaraları  ·  " + ", ".join(map(str, found)) if found
                               else "Kamera bulunamadı. Aygıt bağlantısını ve izinleri kontrol edin.")
