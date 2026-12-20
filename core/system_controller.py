"""Tek bir işçi iş parçacığına ait işletim sistemi bağdaştırıcıları."""
from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from typing import Any

from core.config_manager import Settings
from core.filters import OneEuro2D
from core.gesture_classifier import Intent, MEDIA


class WindowsAudio:
    def __init__(self, warn: Callable[[str], None]) -> None:
        self.endpoint: Any = None
        self.com: Any = None
        self.warn = warn
        self.failed = False
        if sys.platform != "win32":
            self.warn("Sistem sesi yalnızca Windows üzerinde kullanılabilir.")
            return
        try:
            import comtypes
            from pycaw.pycaw import AudioUtilities

            comtypes.CoInitialize()
            self.com = comtypes
            device = AudioUtilities.GetSpeakers()
            if device is None:
                raise OSError("Varsayılan ses çıkışı bulunamadı.")
            self.endpoint = getattr(device, "EndpointVolume", None)
            if self.endpoint is None:
                from ctypes import POINTER, cast
                from pycaw.pycaw import IAudioEndpointVolume
                interface = device.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
                self.endpoint = cast(interface, POINTER(IAudioEndpointVolume))
        except Exception:
            self._disable()

    def _disable(self) -> None:
        logging.exception("Ses aygıtı")
        self.endpoint = None
        if not self.failed:
            self.failed = True
            self.warn("Ses çıkışı kullanılamıyor. Aygıtı kontrol edip kamerayı yeniden başlatın.")

    def read(self) -> int | None:
        if self.endpoint is not None:
            try:
                return round(100 * self.endpoint.GetMasterVolumeLevelScalar())
            except Exception:
                self._disable()
        return None

    def write(self, level: int) -> None:
        if self.endpoint is not None:
            try:
                self.endpoint.SetMasterVolumeLevelScalar(min(100, max(0, level)) / 100, None)
            except Exception:
                self._disable()

    def close(self) -> None:
        self.endpoint = None
        if self.com is not None:
            self.com.CoUninitialize()
            self.com = None


class SystemController:
    def __init__(self, warn: Callable[[str], None], backend: Any = None,
                 audio: Any = None) -> None:
        self.warn, self.gui = warn, backend
        self.filter = OneEuro2D()
        self.held = self.failed = False
        self.audio = audio if audio is not None else WindowsAudio(warn)
        self.volume: int | None = None
        self.last_read = self.last_write = float("-inf")
        self.size = (1, 1)
        try:
            if self.gui is None:
                import pyautogui
                self.gui = pyautogui
            self.gui.PAUSE = 0
            self.gui.FAILSAFE = False
            self.size = tuple(self.gui.size())
        except Exception:
            logging.exception("Giriş aygıtları")
            self.failed = True
            warn("Fare ve medya erişimi yok. Masaüstü izinlerini kontrol edin.")

    def poll_volume(self, now: float) -> int | None:
        if now - self.last_read >= 0.45:
            self.volume = self.audio.read()
            self.last_read = now
        return self.volume

    def release(self) -> None:
        if self.held:
            try:
                self.gui.mouseUp(button="left")
                self.held = False
            except Exception:
                logging.exception("Fare bırakılamadı")
                if sys.platform == "win32":
                    import ctypes
                    ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)
                    self.held = False
                if self.held:
                    self.warn("Sol tuş serbest bırakılamadı. Fareyle sol tıklayın.")

    def reset(self) -> None:
        self.release()
        self.filter.reset()

    def apply(self, cmd: Intent, now: float, cfg: Settings, blocked: bool) -> None:
        if blocked:
            self.reset()
            return
        key = cmd.action
        if key != "drag":
            self.release()
        if key == "volume":
            if now - self.last_write >= 0.055 and cmd.amount != self.volume:
                self.audio.write(cmd.amount)
                self.last_write = now
                self.volume = self.audio.read()
            return
        if self.failed:
            return
        try:
            if key in ("move", "drag") and cmd.point is not None:
                if key == "drag" and not self.held:
                    return
                dest = self.filter.pixel(cmd.point, now, self.size, cfg.min_cutoff,
                                         cfg.beta, cfg.deadzone)
                if dest is not None:
                    self.gui.moveTo(*dest, duration=0)
            elif key == "down":
                self.held = True
                self.gui.mouseDown(button="left")
                self.filter.reset()
            elif key in ("left", "double"):
                # İlk tık zaten gönderildi. İkincisi aynı konumda çift tık oluşturur.
                self.gui.click(button="left")
            elif key == "right":
                self.gui.click(button="right")
            elif key == "scroll":
                # PyAutoGUI 0.9.54 Windows'ta dwData değerini aynen iletir.
                self.gui.scroll(cmd.amount * (120 if sys.platform == "win32" else 1))
            elif key in MEDIA:
                self.gui.press(key)
            elif not cmd.frozen:
                self.filter.reset()
        except Exception:
            logging.exception("Sistem komutu")
            self.failed = True
            self.release()
            self.warn("Fare veya medya komutu başarısız. Kamera yeniden başlatılana kadar kapalı.")

    def close(self) -> None:
        try:
            self.reset()
        finally:
            self.audio.close()
