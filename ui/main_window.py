"""AirControl Studio penceresi, yaşam döngüsü ve sistem tepsisi."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent, QImage, QKeyEvent
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QMainWindow, QMenu, QStackedWidget,
    QSystemTrayIcon, QVBoxLayout, QWidget,
)

from core.config_manager import ConfigManager, Settings
from core.vision_worker import CameraScan, ModelJob, Policy, VisionWorker
from ui.pages.dashboard_page import DashboardPage, meter
from ui.pages.guide_page import GuidePage
from ui.pages.settings_page import SettingsPage
from ui.styles import INK, MINT, MUTED, button, icon, label, row, symbol

PAGES = [
    ("Canlı Kontrol", "Kamera akışını ve algılanan hareketleri izle.", "live"),
    ("Kullanım Kılavuzu", "Hareketleri öğren ve pratik modunda dene.", "book"),
    ("Ayarlar", "Kamera, hâkim el ve hareket kalibrasyonu.", "settings"),
]


def refresh(widget: QWidget, name: str) -> None:
    widget.setObjectName(name)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class MainWindow(QMainWindow):
    def __init__(self, manager: ConfigManager | None = None) -> None:
        super().__init__()
        self.manager = manager or ConfigManager()
        self.cfg = self.manager.load()
        self.model: Path | None = None
        self.download: ModelJob | None = None
        self.scanner: CameraScan | None = None
        self.worker: VisionWorker | None = None
        self.locked = self.paused = self.practice = False
        self.quitting = self.stopping = self.restart = self.want_start = False
        self.streaming = self.waiting = self.dirty = False
        self.setWindowTitle("AirControl Studio")
        self.setWindowIcon(icon("logo", MINT, 64))
        self.setMinimumSize(960, 610)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1290, screen.width() - 30), min(830, screen.height() - 38))
        self._build()
        self._tray()
        self._connect()
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.save)
        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self._render)
        self.render_timer.start(20)
        self._navigate(0)
        self._sync_cfg()
        self._status()
        if self.manager.warning:
            self._alert(self.manager.warning)
        QTimer.singleShot(0, self._prepare)

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        side = QFrame()
        side.setFixedWidth(209)
        side.setObjectName("sidebar")
        menu = QVBoxLayout(side)
        menu.setContentsMargins(15, 24, 15, 20)
        menu.setSpacing(7)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        brand.addWidget(label("AirControl", "brand"))
        brand.addWidget(label("S T U D I O", "caption"))
        logo = row(symbol("logo", MINT, 38))
        logo.addLayout(brand)
        logo.addStretch()
        menu.addLayout(logo)
        menu.addSpacing(30)
        menu.addWidget(label("   ÇALIŞMA ALANI", "caption"))
        menu.addSpacing(2)
        self.nav = []
        for i, (text, _, key) in enumerate(PAGES):
            nav = button("  " + text, key, "nav", MUTED)
            nav.setCheckable(True)
            nav.setMinimumHeight(46)
            nav.clicked.connect(lambda checked=False, idx=i: self._navigate(idx))
            menu.addWidget(nav)
            self.nav.append(nav)
        menu.addStretch()
        self.pause_button = button("  Duraklat", "pause", "ghost", MUTED)
        self.background = button("  Arka Plana Al", "tray", "ghost", MUTED)
        self.exit_button = button("  Çıkış", "exit", "ghost", MUTED)
        for btn in (self.pause_button, self.background, self.exit_button):
            menu.addWidget(btn)
        menu.addSpacing(9)
        line = QFrame()
        line.setObjectName("line")
        menu.addWidget(line)
        menu.addSpacing(7)
        menu.addWidget(label("  Coder by Altan Duran", "signature"))
        menu.addWidget(label("  AIRCONTROL  /  1.0", "caption"))
        layout.addWidget(side)
        main = QVBoxLayout()
        main.setContentsMargins(23, 18, 23, 20)
        main.setSpacing(14)
        heading = QVBoxLayout()
        heading.setSpacing(3)
        self.title = label("", "title")
        self.subtitle = label("", "sub", True)
        heading.addWidget(self.title)
        heading.addWidget(self.subtitle)
        header = row(spacing=10)
        header.addLayout(heading, 1)
        self.model_label = label("Model kontrol ediliyor", "sub")
        self.retry = button("Yeniden Dene", "refresh")
        self.retry.hide()
        self.state = label("Kamera kapalı", "pill")
        self.state.setFixedHeight(32)
        header.addWidget(self.model_label)
        header.addWidget(self.retry)
        header.addWidget(self.state)
        main.addLayout(header)
        self.progress = meter()
        self.progress.hide()
        main.addWidget(self.progress)
        self.alert = QFrame()
        self.alert.setObjectName("alert")
        warning = QHBoxLayout(self.alert)
        warning.setContentsMargins(12, 4, 8, 4)
        self.warning = label("", "warning", True)
        warning.addWidget(self.warning, 1)
        dismiss = button("", "close", "ghost")
        dismiss.setToolTip("Uyarıyı kapat")
        dismiss.clicked.connect(self.alert.hide)
        warning.addWidget(dismiss)
        self.alert.hide()
        main.addWidget(self.alert)
        self.pages = QStackedWidget()
        self.dash = DashboardPage()
        self.guide = GuidePage()
        self.settings = SettingsPage()
        for page in (self.dash, self.guide, self.settings):
            self.pages.addWidget(page)
        main.addWidget(self.pages, 1)
        layout.addLayout(main, 1)

    def _tray(self) -> None:
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        self.menu.addAction("Pencereyi Göster").triggered.connect(self._show)
        self.tray_pause = self.menu.addAction("Kontrolü Duraklat")
        self.tray_pause.triggered.connect(self._pause)
        self.tray_practice = self.menu.addAction("Pratik Modu")
        self.tray_practice.setCheckable(True)
        self.tray_practice.triggered.connect(self._practice)
        self.menu.addSeparator()
        self.menu.addAction("Çıkış").triggered.connect(self.shutdown)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        self.tray.show()

    def _connect(self) -> None:
        self.dash.start.clicked.connect(self._camera)
        self.dash.lock.clicked.connect(lambda: self._lock(not self.locked))
        self.dash.guide.clicked.connect(lambda: self._navigate(1))
        for key, toggle in self.dash.toggles.items():
            toggle.toggled.connect(lambda on, k=key: self._change(k, on))
        self.guide.practice.toggled.connect(self._practice)
        self.settings.changed.connect(self._change)
        self.settings.reset.clicked.connect(lambda: self._replace(Settings()))
        self.settings.save.clicked.connect(self.save)
        self.settings.scan.clicked.connect(self._scan)
        self.retry.clicked.connect(self._prepare)
        self.background.clicked.connect(self._background)
        self.pause_button.clicked.connect(self._pause)
        self.exit_button.clicked.connect(self.shutdown)

    def _navigate(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.title.setText(PAGES[index][0])
        self.subtitle.setText(PAGES[index][1])
        for i, nav in enumerate(self.nav):
            nav.setChecked(index == i)
            nav.setIcon(icon(PAGES[i][2], MINT if i == index else MUTED))
        if self.worker:
            self.worker.preview = self.isVisible() and index != 2

    @Slot(str)
    def _alert(self, message: str) -> None:
        self.warning.setText(message)
        self.alert.show()
        if not self.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.showMessage("AirControl Studio", message)

    def _status(self) -> None:
        busy = self.worker is not None
        if self.quitting:
            text = "Kapatılıyor"
        elif self.stopping:
            text = "Durduruluyor"
        elif self.paused:
            text = "Duraklatıldı"
        elif self.waiting:
            text = "Devam için elini kadrajdan çek"
        elif self.practice:
            text = "Pratik modu"
        elif self.locked:
            text = "Kilitli"
        elif self.streaming:
            text = "Canlı kontrol"
        elif busy:
            text = "Kamera açılıyor"
        else:
            text = "Kamera kapalı"
        self.state.setText("●  " + text)
        refresh(self.state, "tag" if self.streaming and not self.paused and not self.locked else "pill")
        self.tray.setToolTip("AirControl Studio  ·  " + text)
        self.pause_button.setText("  Devam Et" if self.paused else "  Duraklat")
        self.pause_button.setIcon(icon("play" if self.paused else "pause"))
        self.tray_pause.setText("Kontrole Devam Et" if self.paused else "Kontrolü Duraklat")
        self.tray_practice.setChecked(self.practice)
        self.dash.start.setText("Kamerayı Durdur" if busy else "Kamerayı Başlat")
        self.dash.start.setIcon(icon("stop", "#ffabb9") if busy else icon("play", INK))
        refresh(self.dash.start, "stop" if busy else "main")
        self.dash.start.setEnabled(not self.stopping and self.scanner is None and self.model is not None)
        self.settings.scan.setEnabled(not busy and self.scanner is None)
        self.guide.practice.setEnabled(not self.stopping and self.scanner is None)
        self.tray_practice.setEnabled(self.guide.practice.isEnabled())
        self.dash.sync(self.cfg, self.locked, self.practice)

    def _sync_cfg(self) -> None:
        self.settings.sync(self.cfg)
        self.guide.sync(self.cfg)
        self.dash.sync(self.cfg, self.locked, self.practice)

    def _change(self, key: str, value: Any) -> None:
        if key == "hand" and type(value) is bool:
            value = self.cfg.preferred_hand if value else "Both"
        self._replace(self.cfg.changed(**{key: value}))

    def _replace(self, cfg: Settings) -> None:
        switch_camera = (self.cfg.cam_index, self.cfg.resolution) != (cfg.cam_index, cfg.resolution)
        self.cfg = cfg
        self.dirty = True
        self.settings.feedback.setText("Değişiklikler uygulanıyor…")
        self.save_timer.start(650)
        self._sync_cfg()
        if switch_camera and self.worker:
            self.restart = True
            self._stop()
        else:
            self._publish()

    @Slot()
    def save(self) -> None:
        self.save_timer.stop()
        try:
            self.manager.save(self.cfg)
            self.dirty = False
            self.settings.feedback.setText("Ayarlar kaydedildi.")
        except OSError:
            logging.exception("Ayarlar")
            self.settings.feedback.setText("Kaydetme başarısız.")
            self._alert("Ayarlar yazılamadı. Proje klasörünün yazma iznini kontrol edin.")

    def _publish(self) -> None:
        if self.worker:
            self.worker.configure(self.cfg, self.locked, self.practice, self.paused)

    @Slot()
    def _prepare(self) -> None:
        if self.download or self.quitting:
            return
        self.retry.hide()
        self.model_label.setText("Model kontrol ediliyor")
        self.download = ModelJob()
        self.download.progress.connect(self._progress)
        self.download.ready.connect(self._ready)
        self.download.error.connect(self._model_error)
        self.download.finished.connect(self._model_done)
        self.download.start()

    @Slot(int)
    def _progress(self, value: int) -> None:
        self.progress.setVisible(value < 100)
        self.progress.setValue(value)
        self.model_label.setText(f"Model indiriliyor  %{value}" if value < 100 else "Model hazır")

    @Slot(object)
    def _ready(self, path: Path) -> None:
        self.model = path
        self.model_label.setText("Model hazır")
        if self.warning.text() != self.manager.warning:
            self.alert.hide()
        self._status()
        if self.want_start:
            self._start()

    @Slot(str)
    def _model_error(self, message: str) -> None:
        self.model_label.setText("Model eksik")
        self.progress.hide()
        self.retry.show()
        self._alert(message)
        self._practice(False)

    @Slot()
    def _model_done(self) -> None:
        self.download.deleteLater()
        self.download = None
        self._finish_if_idle()

    @Slot()
    def _scan(self) -> None:
        if self.scanner or self.worker:
            return
        self.settings.scan_info.setText("Kameralar taranıyor…")
        self.scanner = CameraScan()
        self.scanner.result.connect(self.settings.list_cameras)
        self.scanner.finished.connect(self._scanned)
        self._status()
        self.scanner.start()

    @Slot()
    def _scanned(self) -> None:
        self.scanner.deleteLater()
        self.scanner = None
        self._status()
        if self.want_start and self.model:
            self._start()
        self._finish_if_idle()

    @Slot()
    def _camera(self) -> None:
        if self.worker:
            self.restart = False
            self._stop()
        else:
            self._start()

    def _start(self) -> None:
        if self.worker or self.scanner or self.quitting or not self.model:
            return
        self.want_start = self.waiting = False
        self.alert.hide()
        worker = VisionWorker(self.model, Policy(self.cfg, self.locked, self.practice, self.paused))
        self.worker = worker
        worker.error.connect(self._alert)
        worker.warning.connect(self._alert)
        worker.lock_changed.connect(self._worker_lock)
        worker.notice.connect(self.dash.preview.message)
        worker.detected.connect(self.guide.recognize)
        worker.finished.connect(self._stopped)
        self._status()
        worker.start()

    def _stop(self) -> None:
        if self.worker:
            self.stopping = True
            self.worker.requestInterruption()
            self._status()

    @Slot()
    def _stopped(self) -> None:
        self.worker.deleteLater()
        self.worker = None
        self.stopping = self.streaming = self.waiting = False
        self.dash.clear()
        self.guide.preview.set_image(QImage())
        if self.restart and not self.quitting:
            self.restart = False
            self._start()
        else:
            self._practice(False)
        self._status()
        self._finish_if_idle()

    @Slot()
    def _render(self) -> None:
        if not self.worker or self.stopping:
            return
        sample = self.worker.take()
        if sample is None:
            return
        if not self.streaming or self.waiting != sample.waiting:
            self.streaming, self.waiting = True, sample.waiting
            self._status()
        if self.isVisible():
            self.dash.show_sample(sample, self.locked, self.practice, self.paused)
            self.guide.preview.set_image(sample.image)
            self.guide.observe(sample.intent, self.paused)

    @Slot(bool)
    def _worker_lock(self, locked: bool) -> None:
        if self.worker and self.worker.policy.locked == locked:
            self.locked = locked
            self._status()

    def _lock(self, locked: bool) -> None:
        self.locked = locked
        self._publish()
        self._status()

    @Slot()
    def _pause(self) -> None:
        self.paused = not self.paused
        self._publish()
        self._status()

    @Slot(bool)
    def _practice(self, enabled: bool) -> None:
        self.practice = enabled
        self.guide.set_practice(enabled)
        self.want_start = enabled and self.worker is None
        if enabled:
            self.paused = self.waiting = False
            if self.model is None:
                self._prepare()
            else:
                self._start()
        self._publish()
        self._status()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._lock(True)
        else:
            super().keyPressEvent(event)

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self._show()

    @Slot()
    def _show(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if self.worker:
            self.worker.preview = self.pages.currentIndex() != 2

    @Slot()
    def _background(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.showMinimized()
            self._alert("Sistem tepsisi kullanılamıyor. Pencere görev çubuğuna küçültüldü.")
            return
        if self.worker:
            self.worker.preview = False
        self.hide()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.quitting and not any((self.worker, self.download, self.scanner)):
            event.accept()
            return
        event.ignore()
        if not self.quitting:
            if self.cfg.minimize_to_tray and QSystemTrayIcon.isSystemTrayAvailable():
                self._background()
            else:
                self.shutdown()

    @Slot()
    def shutdown(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        self.want_start = self.restart = False
        self.render_timer.stop()
        if self.dirty:
            self.save()
        self.centralWidget().setEnabled(False)
        self.tray.hide()
        self._stop()
        for job in (self.scanner, self.download):
            if job:
                job.requestInterruption()
        self._status()
        self._finish_if_idle()

    def _finish_if_idle(self) -> None:
        if self.quitting and not any((self.worker, self.download, self.scanner)):
            self.close()
            QApplication.quit()

    @Slot()
    def final_cleanup(self) -> None:
        """Oturum kapatılırken olay döngüsünün dışarıdan durdurulması için yedek yol."""
        for job in (self.worker, self.scanner, self.download):
            if job is not None:
                job.requestInterruption()
                job.wait()
        if self.dirty:
            self.save()
