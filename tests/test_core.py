from __future__ import annotations

import hashlib
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from types import SimpleNamespace

import numpy as np

from core.config_manager import ConfigManager, Settings
from core.filters import OneEuro2D
from core.gesture_classifier import GestureClassifier, Intent, Observation, observe
from core.hand_tracker import Hand, HandTracker, draw_overlay
from core.system_controller import SystemController, WindowsAudio
from utils import model_downloader as downloader


def pose(opened: tuple[int, ...] = (), thumb: str = "") -> list[tuple[float, float]]:
    """Piksel cinsinden 21 sentetik eklem. Parmak numaraları 0–3."""
    p = [(200.0, 300.0), (157, 269), (147, 245), (168, 231), (192, 232)]
    for k, x in enumerate((167, 200, 230, 256)):
        y = 200 + abs(k-1) * 5
        p += [(x, y), (x, y-36), (x, y-60), (x, y-86)] if k in opened else [
            (x, y), (x, y-25), (x, y+5), (x-4, y+30)]
    if thumb:
        direction = {"playpause": (0, -1), "nexttrack": (1, 0), "prevtrack": (-1, 0)}[thumb]
        start = 255 if thumb == "nexttrack" else 135
        p[2:5] = [(start + direction[0]*i, 217 + direction[1]*i) for i in (0, 35, 70)]
    return p


class Gestures(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = Settings(debounce=1)
        self.engine = GestureClassifier()

    def step(self, name: str, t: float, **kwargs) -> Intent:
        return self.engine.step(Observation(name, **kwargs), t, self.cfg)

    def test_scaled_poses_and_mirrored_media(self) -> None:
        for fingers, name in [((), "lock"), ((0,), "move"), ((0, 1), "right"),
                              ((0, 3), "volume"), ((0, 1, 2, 3), "scroll")]:
            a = pose(fingers)
            for factor in (0.3, 1.0, 5):
                b = [(factor*x, factor*y) for x, y in a]
                result = observe(b, (round(400*factor),) * 2, self.cfg)
                self.assertEqual(result.pose, name)
                self.assertAlmostEqual(result.pinch, observe(a, (400, 400), self.cfg).pinch)
        for key in ("playpause", "nexttrack", "prevtrack"):
            self.assertEqual(observe(pose(thumb=key), (400, 400), self.cfg).pose, key)
        self.assertIsNone(observe([(0, 0)]*21, (400, 400), self.cfg))

    def test_bent_index_and_mapping(self) -> None:
        p = pose((0,))
        p[8], p[4] = (135, 180), (130, 185)
        self.assertEqual(observe(p, (400, 400), self.cfg, "move", True).pose, "move")
        p[8] = (1, 399)
        self.assertEqual(observe(p, (400, 400), self.cfg).point, (0.0, 1.0))

    def test_debounce_and_disable(self) -> None:
        self.cfg = Settings(debounce=3)
        for t in (0, .03):
            self.assertFalse(self.step("move", t).action)
        self.assertEqual(self.step("move", .06).action, "move")
        self.cfg = self.cfg.changed(mouse=False)
        self.assertFalse(self.step("move", .09).action)
        self.assertFalse(self.step("move", .12).action)

    def test_freeze_hysteresis_and_double(self) -> None:
        self.assertEqual(self.step("move", 0).action, "move")
        self.assertTrue(self.step("move", .01, pinch=.36).frozen)
        for t, d in [(.02, .24), (.05, .28), (.09, .32)]:
            result = self.step("move", t, pinch=d)
            self.assertTrue(result.frozen)
            self.assertFalse(result.action)
        self.assertEqual(self.step("move", .10, pinch=.35).action, "left")
        self.assertTrue(self.step("move", .12).frozen)
        self.step("move", .2, pinch=.20)
        self.assertEqual(self.step("move", .3, pinch=.5).action, "double")

    def test_unarmed_contact_and_target_change(self) -> None:
        self.step("move", 0, pinch=.1)
        self.assertEqual(self.step("move", .1).action, "move")
        self.step("move", .2, pinch=.1)
        self.assertEqual(self.step("move", .3).action, "left")
        self.step("move", .31, point=(.95, .9))
        self.step("move", .4, pinch=.1)
        self.assertEqual(self.step("move", .45).action, "left")

    def test_drag_drop_without_click(self) -> None:
        self.step("move", 0)
        self.step("move", .1, pinch=.20)
        self.assertEqual(self.step("move", .46, pinch=.20).action, "down")
        drag = self.step("move", .5, point=(.8, .7), pinch=.27)
        self.assertEqual((drag.action, drag.point), ("drag", (.8, .7)))
        self.assertEqual(self.step("move", .6, pinch=.5).action, "up")

    def test_interrupted_pinch_does_not_click(self) -> None:
        self.step("move", 0)
        self.step("move", .1, pinch=.2)
        self.engine.step(None, .15, self.cfg)
        self.assertEqual(self.step("move", .2).action, "move")

    def test_right_hysteresis(self) -> None:
        self.assertEqual([self.step("right", i*.04, fingers=d).action
                          for i, d in enumerate((.6, .18, .23, .19, .4, .19))],
                         ["", "right", "", "", "", "right"])

    def test_audio_and_scroll(self) -> None:
        self.assertEqual(self.step("volume", 0, pinch=.1).amount, 0)
        self.assertEqual(self.step("volume", .1, pinch=1.5).amount, 100)
        self.step("scroll", .2, palm_y=200, scale=100)
        self.assertGreater(self.step("scroll", .3, palm_y=180, scale=100).amount, 0)
        self.assertLess(self.step("scroll", .4, palm_y=200, scale=100).amount, 0)

    def test_cooldown_one_shot(self) -> None:
        self.assertEqual(self.step("nexttrack", 0).action, "nexttrack")
        self.assertFalse(self.step("prevtrack", .25).action)
        self.assertEqual(self.step("prevtrack", 1.21).action, "prevtrack")
        self.assertFalse(self.step("prevtrack", 4).action)

    def test_lock_both_ways_and_no_repeating(self) -> None:
        fist = Observation("lock")
        self.engine.step(fist, 0, self.cfg)
        self.assertAlmostEqual(self.engine.step(fist, .6, self.cfg).progress, .5)
        self.assertEqual(self.engine.step(fist, 1.21, self.cfg).action, "toggle")
        self.assertFalse(self.engine.step(fist, 3, self.cfg, True).action)
        for name in ("move", "nexttrack", "scroll", "volume", "right"):
            self.assertFalse(self.engine.step(Observation(name), 4, self.cfg, True).action)
        self.engine.step(fist, 5, self.cfg, True)
        self.assertEqual(self.engine.step(fist, 6.21, self.cfg, True).action, "toggle")

    def test_handedness_and_overlay(self) -> None:
        tracker = object.__new__(HandTracker)
        tracker.previous = None
        right = Hand(tuple(pose((0,))), "Right", .95)
        left = Hand(tuple(pose()), "Left", .99)
        self.assertEqual(tracker.select([right, left], "Right"), (right, True))
        self.assertEqual(tracker.select([left, right], "Both"), (right, False))
        self.assertEqual(tracker.select([left], "Right"), (None, True))
        frame = np.zeros((400, 400, 3), dtype=np.uint8)
        draw_overlay(frame, right, Intent("move"), self.cfg)
        self.assertTrue(frame.any())


class Infrastructure(unittest.TestCase):
    def test_filter_adaptive_deadzone(self) -> None:
        fixed, fast = OneEuro2D(), OneEuro2D()
        for f in (fixed, fast):
            f.update((0, 0), 0, 1, 0)
        self.assertGreater(fast.update((1, 1), .03, 1, 8)[0],
                           fixed.update((1, 1), .03, 1, 0)[0])
        f = OneEuro2D()
        self.assertEqual(f.pixel((.5, .5), 0, (101, 101), 1, 8, 4), (50, 50))
        self.assertIsNone(f.pixel((.51, .5), .02, (101, 101), 1, 8, 4))

    def test_json_roundtrip_and_corruption(self) -> None:
        with TemporaryDirectory() as d:
            manager = ConfigManager(Path(d) / "settings.json")
            cfg = Settings().changed(hand="Left", beta=4.2, media=False)
            manager.save(cfg)
            self.assertEqual(manager.load(), cfg)
            manager.path.write_text('{"hand":[],"margin":9,"beta":NaN,"mouse":"no"}')
            self.assertEqual(manager.load(), Settings())
            manager.path.write_text("{")
            self.assertEqual(manager.load(), Settings())
            self.assertTrue(manager.warning)

    def test_download_verifies_and_reuses(self) -> None:
        data = b"fixture" * 11000
        with TemporaryDirectory() as d, patch.object(downloader, "SIZE", len(data)), \
                patch.object(downloader, "DIGEST", hashlib.sha256(data).hexdigest()), \
                patch.object(downloader, "urlopen", return_value=io.BytesIO(data)) as get:
            path = Path(d) / "test.task"
            path.write_bytes(b"broken")
            progress: list[int] = []
            for _ in range(2):
                downloader.ensure_model(progress.append, lambda: False, path)
            get.assert_called_once()
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(progress[-1], 100)
            self.assertFalse(list(path.parent.glob("*.part")))

    def test_download_offline_and_abort(self) -> None:
        with TemporaryDirectory() as d, patch.object(downloader, "urlopen", side_effect=TimeoutError):
            path = Path(d) / "test.task"
            with self.assertRaises(RuntimeError):
                downloader.ensure_model(Mock(), lambda: False, path)
            with self.assertRaises(InterruptedError):
                downloader.ensure_model(Mock(), lambda: True, path)
            self.assertFalse(list(Path(d).iterdir()))

    def test_no_os_writes_in_sandbox(self) -> None:
        backend, audio = Mock(), Mock()
        backend.size.return_value = (1000, 800)
        control = SystemController(Mock(), backend, audio)
        backend.reset_mock()
        for action in ("move", "left", "double", "down", "drag", "right", "volume",
                       "scroll", "playpause", "nexttrack", "prevtrack"):
            control.apply(Intent(action, action, (.5, .5), 20), 1, Settings(), True)
        self.assertFalse(backend.mock_calls)
        audio.write.assert_not_called()

    def test_release_on_transition_shutdown_and_sandbox(self) -> None:
        gui = Mock()
        gui.size.return_value = (1000, 800)
        ctrl = SystemController(Mock(), gui, Mock())
        for blocked in (False, True):
            ctrl.apply(Intent("drag", "down"), 0, Settings(), False)
            ctrl.apply(Intent(), .1, Settings(), blocked)
        ctrl.apply(Intent("drag", "down"), .2, Settings(), False)
        ctrl.close()
        self.assertEqual(gui.mouseUp.call_count, 3)
        self.assertFalse(ctrl.held)

    def test_control_click_count_scroll_and_media(self) -> None:
        gui = Mock()
        gui.size.return_value = (1000, 800)
        ctrl = SystemController(Mock(), gui, Mock())
        for action in ("left", "double", "scroll", "playpause"):
            ctrl.apply(Intent(action, action, amount=2), .1, Settings(), False)
        self.assertEqual(gui.click.call_count, 2)
        gui.press.assert_called_once_with("playpause")
        gui.scroll.assert_called_once_with(240 if sys.platform == "win32" else 2)
        self.assertFalse(gui.FAILSAFE)
        self.assertEqual(gui.PAUSE, 0)

    def test_modern_and_legacy_pycaw(self) -> None:
        for legacy in (False, True):
            com = Mock()
            endpoint = Mock()
            endpoint.GetMasterVolumeLevelScalar.return_value = .42
            device = SimpleNamespace(Activate=Mock()) if legacy else SimpleNamespace(EndpointVolume=endpoint)
            pycaw = Mock()
            pycaw.AudioUtilities.GetSpeakers.return_value = device
            modules = {"comtypes": com, "pycaw": Mock(), "pycaw.pycaw": pycaw}
            with patch.object(sys, "platform", "win32"), patch.dict(sys.modules, modules), \
                    patch("ctypes.POINTER"), patch("ctypes.cast", return_value=endpoint):
                warn = Mock()
                audio = WindowsAudio(warn)
                warn.assert_not_called()
                self.assertEqual(audio.read(), 42)
                audio.write(75)
                endpoint.SetMasterVolumeLevelScalar.assert_called_once_with(.75, None)
                audio.close()
                com.CoUninitialize.assert_called_once()
                if legacy:
                    device.Activate.assert_called_once()

    def test_non_windows_volume(self) -> None:
        with patch.object(sys, "platform", "linux"):
            warn = Mock()
            audio = WindowsAudio(warn)
            audio.write(50)
            self.assertIsNone(audio.read())
            audio.close()
            warn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
