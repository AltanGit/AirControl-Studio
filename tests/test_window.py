"""Sanal kamera ve sahte giriş aygıtlarıyla uçtan uca Qt testi."""
from __future__ import annotations

import os
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable
from unittest.mock import Mock, patch

import numpy as np

from core.config_manager import ConfigManager
from core.hand_tracker import Hand
from core.system_controller import SystemController
from tests.test_core import pose

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
except ModuleNotFoundError:
    QApplication = None


class Source:
    def __init__(self) -> None:
        self.released = False

    def isOpened(self) -> bool:
        return True

    def set(self, key: int, value: int) -> bool:
        return True

    def read(self) -> tuple[bool, np.ndarray]:
        time.sleep(.018)
        return True, np.zeros((400, 400, 3), dtype=np.uint8)

    def release(self) -> None:
        self.released = True


@unittest.skipIf(QApplication is None, "PySide6 bulunamadı")
class WindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from ui.styles import QSS
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(QSS)
        cls.app.setQuitOnLastWindowClosed(False)

    def spin(self, ready: Callable[[], bool]) -> None:
        deadline = time.monotonic() + 4
        while not ready() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.005)
        self.assertTrue(ready())

    def setUp(self) -> None:
        import core.vision_worker as workers
        from ui.main_window import MainWindow
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = self.stack.enter_context(TemporaryDirectory())
        self.device = Mock()
        self.device.size.return_value = (1600, 900)
        self.audio = Mock()
        self.audio.read.return_value = 40
        self.source = Source()
        self.hand: Hand | None = Hand(tuple(pose((0,))), "Right", .99)
        tracker = Mock()
        tracker.detect.side_effect = lambda *args: (self.hand, False)
        self.stack.enter_context(patch.object(workers, "ensure_model", return_value=Path("local.task")))
        self.stack.enter_context(patch.object(workers, "open_camera", return_value=self.source))
        self.stack.enter_context(patch.object(workers, "HandTracker", return_value=tracker))
        self.stack.enter_context(patch.object(workers, "SystemController",
            side_effect=lambda warn: SystemController(warn, self.device, self.audio)))
        self.win = MainWindow(ConfigManager(Path(directory) / "settings.json"))
        self.win.show()
        self.spin(lambda: self.win.model is not None and self.win.download is None)

    def tearDown(self) -> None:
        self.win.shutdown()
        self.spin(lambda: self.win.worker is None and self.win.scanner is None)
        self.win.final_cleanup()
        self.win.deleteLater()
        self.app.processEvents()

    def test_practice_pause_resume_drag_and_exit(self) -> None:
        w = self.win
        w.nav[1].click()
        w.guide.practice.click()
        self.spin(lambda: w.streaming and w.guide.active == "move")
        self.assertTrue(w.guide.cards["move"][1].isVisible())
        self.assertFalse(w.guide.preview.image.isNull())
        self.device.moveTo.assert_not_called()
        w.tray_practice.trigger()
        self.spin(lambda: w.waiting)
        self.device.moveTo.assert_not_called()
        self.hand = None
        self.spin(lambda: not w.waiting)
        self.hand = Hand(tuple(pose((0,))), "Right", .99)
        self.spin(lambda: self.device.moveTo.called)
        pinch = pose((0,))
        pinch[4] = pinch[8]
        self.hand = Hand(tuple(pinch), "Right", .99)
        self.spin(lambda: self.device.mouseDown.called)
        w.tray_pause.trigger()
        self.spin(lambda: self.device.mouseUp.called)
        self.assertTrue(w.paused)
        w.shutdown()
        self.spin(lambda: w.worker is None)
        self.assertTrue(self.source.released)
        self.device.click.assert_not_called()
        self.audio.write.assert_not_called()

    def test_camera_failure_and_recovery(self) -> None:
        w = self.win
        self.source.isOpened = Mock(return_value=False)
        w.dash.start.click()
        self.spin(lambda: w.worker is None and w.alert.isVisible())
        self.assertTrue(self.source.released)
        self.source.isOpened.return_value = True
        w.dash.start.click()
        self.spin(lambda: w.streaming)
        w.dash.lock.click()
        self.assertTrue(w.locked)
        w.dash.start.click()
        self.spin(lambda: w.worker is None)

    def test_settings_sync_save_and_reset(self) -> None:
        w = self.win
        w.nav[2].click()
        w.settings.selectors["hand"].setCurrentIndex(2)
        self.assertEqual(w.cfg.hand, "Left")
        w.dash.toggles["hand"].click()
        self.assertEqual(w.cfg.hand, "Both")
        w.dash.toggles["hand"].click()
        self.assertEqual(w.cfg.hand, "Left")
        w.settings.sliders["beta"][0].setValue(90)
        self.assertEqual(w.cfg.beta, 9.0)
        w.settings.switches["mouse"].click()
        w.settings.save.click()
        self.assertEqual(w.manager.load(), w.cfg)
        self.assertFalse(w.cfg.mouse)
        w.settings.reset.click()
        self.assertTrue(w.cfg.mouse)
        self.assertEqual(w.cfg.hand, "Both")

    def test_practice_volume_media_and_lock(self) -> None:
        w = self.win
        w.nav[1].click()
        w.guide.practice.click()
        self.hand = Hand(tuple(pose((0, 3))), "Right", .99)
        self.spin(lambda: w.guide.active == "volume")
        self.hand = Hand(tuple(pose(thumb="nexttrack")), "Right", .99)
        self.spin(lambda: w.guide.active == "nexttrack")
        self.hand = Hand(tuple(pose()), "Right", .99)
        self.spin(lambda: w.guide.progress.value() == 100)
        self.assertFalse(w.locked)
        self.audio.write.assert_not_called()
        self.device.press.assert_not_called()
        self.device.click.assert_not_called()

    def test_nav_filter_camera_scan(self) -> None:
        w = self.win
        w.dash.guide.click()
        w.guide.filters[3].click()
        self.assertFalse(w.guide.cards["move"][0].isVisible())
        self.assertTrue(w.guide.cards["playpause"][0].isVisible())
        w.nav[2].click()
        w.settings.scan.click()
        self.spin(lambda: w.scanner is None)
        self.assertIn("0, 1", w.settings.scan_info.text())


if __name__ == "__main__":
    unittest.main()
