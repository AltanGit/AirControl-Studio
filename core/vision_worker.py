"""Kamera ve çıkarım için ayrı QThread döngüleri. Kuyrukta yalnız son kare tutulur."""
from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Lock

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from core.config_manager import Settings
from core.gesture_classifier import GestureClassifier, Intent, TITLES, MEDIA
from core.hand_tracker import HandTracker, draw_overlay
from core.system_controller import SystemController
from utils.model_downloader import ensure_model


class ModelJob(QThread):
    progress = Signal(int)
    ready = Signal(object)
    error = Signal(str)

    def run(self) -> None:
        try:
            path = ensure_model(self.progress.emit, self.isInterruptionRequested)
            if not self.isInterruptionRequested():
                self.ready.emit(path)
        except InterruptedError:
            return
        except Exception as exc:
            logging.exception("Model")
            self.error.emit(str(exc))


def open_camera(index: int) -> cv2.VideoCapture:
    if sys.platform == "win32":
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if capture.isOpened():
            return capture
        capture.release()
    return cv2.VideoCapture(index)


class CameraScan(QThread):
    result = Signal(list)

    def run(self) -> None:
        indices: list[int] = []
        for index in range(6):
            if self.isInterruptionRequested():
                return
            try:
                camera = open_camera(index)
                try:
                    if camera.isOpened():
                        indices.append(index)
                finally:
                    camera.release()
            except cv2.error:
                logging.warning("Kamera %s taranamadı.", index)
        self.result.emit(indices)


class CameraSource(QThread):
    def __init__(self, cfg: Settings) -> None:
        super().__init__()
        self.cfg = cfg
        self.frames: Queue[tuple[float, np.ndarray]] = Queue(maxsize=1)
        self.failure = ""

    def run(self) -> None:
        camera = None
        try:
            camera = open_camera(self.cfg.cam_index)
            if not camera.isOpened():
                self.failure = ("Kamera açılamadı. Aygıtı, kamera izinlerini ve kamerayı "
                                "kullanan diğer uygulamaları kontrol edin.")
                return
            w, h = map(int, self.cfg.resolution.split("x"))
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            misses = 0
            while not self.isInterruptionRequested():
                ok, data = camera.read()
                if not ok or data is None or not data.size:
                    misses += 1
                    if misses >= 10:
                        self.failure = "Kamera görüntü vermiyor. Bağlantıyı ve kamera seçimini kontrol edin."
                        return
                    self.msleep(40)
                    continue
                misses = 0
                packet = (time.monotonic(), data)
                try:
                    self.frames.put_nowait(packet)
                except Full:
                    try:
                        self.frames.get_nowait()
                    except Empty:
                        logging.debug("Kare zaten tüketildi.")
                    self.frames.put_nowait(packet)
        except Exception:
            logging.exception("Kamera sürücüsü")
            self.failure = "Kamera sürücüsü hata verdi. Başka bir kamera veya çözünürlük seçin."
        finally:
            if camera is not None:
                camera.release()


@dataclass(frozen=True, slots=True)
class Policy:
    cfg: Settings
    locked: bool = False
    practice: bool = False
    paused: bool = False
    generation: int = 0


@dataclass(frozen=True, slots=True)
class Sample:
    image: QImage
    intent: Intent
    side: str
    fps: float
    volume: int | None
    size: str
    waiting: bool


class VisionWorker(QThread):
    error = Signal(str)
    warning = Signal(str)
    notice = Signal(str)
    lock_changed = Signal(bool)
    detected = Signal(str)

    def __init__(self, model: Path, policy: Policy) -> None:
        super().__init__()
        self.model = model
        self.mutex = Lock()
        self.policy = policy
        self.latest: Sample | None = None
        self.preview = True

    def configure(self, cfg: Settings, locked: bool, practice: bool, paused: bool) -> None:
        with self.mutex:
            old = self.policy
            changed = ((old.locked, old.practice, old.paused) != (locked, practice, paused)
                       or old.cfg.hand != cfg.hand or old.cfg.mouse != cfg.mouse
                       or old.cfg.fist_lock != cfg.fist_lock)
            self.policy = Policy(cfg, locked, practice, paused, old.generation + int(changed))

    def take(self) -> Sample | None:
        with self.mutex:
            result, self.latest = self.latest, None
            return result

    def run(self) -> None:
        source = CameraSource(self.policy.cfg)
        control = tracker = None
        try:
            tracker = HandTracker(self.model)
            control = SystemController(self.warning.emit)
            source.start()
            self._loop(source, control, tracker)
        except Exception:
            logging.exception("El takibi")
            self.error.emit("El takibi başlatılamadı veya kesildi. Modeli, kamera ayarlarını "
                            "ve kurulu paketleri kontrol edin.")
        finally:
            source.requestInterruption()
            for resource in (control, tracker):
                if resource is not None:
                    try:
                        resource.close()
                    except Exception:
                        logging.exception("Kaynak kapatılamadı")
            if source.isRunning():
                source.wait()

    def _loop(self, source: CameraSource, control: SystemController, tracker: HandTracker) -> None:
        engine = GestureClassifier()
        last = time.monotonic()
        previous = self.policy
        waiting = False
        fps, first = 0.0, True
        last_preview = 0.0
        while not self.isInterruptionRequested():
            with self.mutex:
                policy = self.policy
            cfg = policy.cfg
            if previous.generation != policy.generation:
                control.reset()
                engine.reset()
                if (previous.practice and not policy.practice) or (previous.paused and not policy.paused):
                    waiting = True
                if policy.practice:
                    waiting = False
                previous = policy
            try:
                timestamp, raw = source.frames.get(timeout=0.06)
            except Empty:
                if time.monotonic() - last > 0.25:
                    control.reset()
                    engine.reset()
                if source.failure:
                    self.error.emit(source.failure)
                    return
                if time.monotonic() - last > (12 if first else 4):
                    self.error.emit("Kamera yanıt vermiyor. Bağlantıyı kontrol edip tekrar deneyin.")
                    return
                continue
            if time.monotonic() - timestamp > 0.35:
                control.reset()
                engine.reset()
                continue
            frame = cv2.flip(raw, 1)
            h, w = frame.shape[:2]
            hand, changed = tracker.detect(frame, timestamp, cfg.hand)
            now = time.monotonic()
            if changed or now - last > 0.35:
                engine.reset()
                control.reset()
            if not first:
                instant = 1 / max(0.001, now - last)
                fps = instant if not fps else 0.88 * fps + 0.12 * instant
            last, first = now, False
            if hand is None:
                waiting = False
            if hand is None or policy.paused or waiting or now - timestamp > 0.45:
                intent = Intent()
                engine.reset()
            else:
                intent = engine.process(hand.points, (w, h), now, cfg,
                                        policy.locked and not policy.practice)

            # Çıkarım sürerken değişen izinlerle eski kareyi çalıştırma.
            with self.mutex:
                stale = self.policy != policy or self.isInterruptionRequested()
                toggle = not stale and intent.action == "toggle" and not policy.practice
                if toggle:
                    self.policy = replace(policy, locked=not policy.locked)
            if stale:
                control.reset()
                engine.reset()
                continue
            if toggle:
                self.lock_changed.emit(not policy.locked)
            blocked = policy.locked or policy.practice or policy.paused or waiting or toggle
            control.apply(intent, now, cfg, blocked)
            volume = control.poll_volume(now)
            if intent.action in {"left", "double", "right", "down", "up", "toggle"} | MEDIA:
                self.detected.emit(intent.gesture)
                if intent.action == "toggle" and not policy.practice:
                    self.notice.emit("Kontrol açıldı" if policy.locked else "Kontrol kilitlendi")
                else:
                    self.notice.emit(TITLES[intent.gesture])
            if now - last_preview < (1 / 60 if self.preview else 0.25):
                continue
            last_preview = now
            image = QImage()
            if self.preview:
                draw_overlay(frame, hand, intent, cfg)
                if w > 1280:
                    frame = cv2.resize(frame, (1280, round(h * 1280 / w)), interpolation=cv2.INTER_AREA)
                image = QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],
                               QImage.Format.Format_BGR888).copy()
            with self.mutex:
                self.latest = Sample(image, intent, hand.side if hand else "", fps, volume,
                                     f"{w} × {h}", waiting)
