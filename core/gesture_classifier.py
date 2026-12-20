"""Saf hareket motoru. Bu katman işletim sistemine erişmez."""
from __future__ import annotations

from dataclasses import dataclass
from math import dist
from typing import Sequence

from core.config_manager import Settings
from core.filters import Point, clamp

TITLES = {
    "idle": "Beklemede", "move": "İmleç", "pinch": "Hedef sabit",
    "left": "Sol tık", "double": "Çift tık", "drag": "Sürükleme",
    "drop": "Bırakıldı", "right": "Sağ tık", "volume": "Ses düzeyi",
    "scroll": "Kaydırma", "playpause": "Oynat / Duraklat",
    "nexttrack": "Sonraki parça", "prevtrack": "Önceki parça", "lock": "Yumruk",
}
MEDIA = {"playpause", "nexttrack", "prevtrack"}


@dataclass(frozen=True, slots=True)
class Observation:
    pose: str
    point: Point = (0.5, 0.5)
    pinch: float = 1.0
    fingers: float = 1.0
    palm_y: float = 0.0
    scale: float = 1.0


@dataclass(frozen=True, slots=True)
class Intent:
    gesture: str = "idle"
    action: str = ""
    point: Point | None = None
    amount: int = 0
    progress: float = 0.0
    frozen: bool = False


def straight(a: Point, b: Point, c: Point) -> float:
    """Aynı yöndeki iki kemik için 1. Boyutsuz açı ölçüsü."""
    length = dist(a, b) * dist(b, c)
    if length < 1e-9:
        return -1.0
    return ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) / length


def observe(p: Sequence[Point], size: tuple[int, int], cfg: Settings,
            previous: str = "idle", pinching: bool = False) -> Observation | None:
    """Aynalanmış piksel koordinatları. Bütün el mesafeleri 0–9 uzunluğuna oranlanır."""
    if len(p) != 21:
        return None
    scale = dist(p[0], p[9])
    if scale < 1e-6:
        return None

    def d(a: int, b: int) -> float:
        return dist(p[a], p[b]) / scale

    def extended(i: int) -> bool:
        return (straight(p[i], p[i+1], p[i+3]) > 0.43
                and d(0, i+3) > d(0, i+1) + 0.105 and d(i, i+3) > 0.37)

    index, middle, ring, pinky = (extended(i) for i in (5, 9, 13, 17))
    gap = d(4, 8)
    # Çimdik sırasında bükülen işaret parmağı avucun dışına uzanmaya devam eder.
    reaching = d(0, 8) > 1.06 and d(5, 8) > 0.27
    curled_pinch = (reaching and gap < cfg.pinch + 0.20 and
                    (previous in ("move", "volume") or pinching))
    pose = "idle"
    if index and middle and ring and pinky:
        pose = "scroll"
    elif pinky and not middle and not ring and (index or curled_pinch):
        pose = "volume"
    elif index and middle and not ring and not pinky:
        pose = "right"
    elif not middle and not ring and not pinky:
        if index or curled_pinch:
            pose = "move"
        else:
            dx, dy = (p[4][0] - p[2][0]) / scale, (p[4][1] - p[2][1]) / scale
            thumb = (straight(p[2], p[3], p[4]) > 0.6 and d(2, 4) > 0.40
                     and d(4, 9) > 0.61 and d(4, 5) > 0.40)
            if thumb:
                if -dy > abs(dx) * 1.22:
                    pose = "playpause"
                elif abs(dx) > abs(dy) * 1.22:
                    pose = "nexttrack" if dx > 0 else "prevtrack"
            elif (d(4, 9) < 0.80 and d(0, 4) < 1.20 and
                  all(d(0, i) < 1.19 for i in (8, 12, 16, 20))):
                pose = "lock"
    margin = cfg.margin
    point = tuple(clamp((v / bound - margin) / (1 - 2 * margin))
                  for v, bound in zip(p[8], size))
    return Observation(pose, (point[0], point[1]), gap, d(8, 12),
                       (p[0][1] + p[9][1]) / 2, scale)


class GestureClassifier:
    LOCK_SECONDS = 1.2

    def __init__(self) -> None:
        self.last_media = float("-inf")
        self.reset()

    def reset(self) -> None:
        self.mode = self.candidate = "idle"
        self.frames = 0
        self.started: float | None = None
        self.dragging = self.right_closed = self.fired = False
        self.fist_start: float | None = None
        self.last_click = float("-inf")
        self.last_target: Point | None = None
        self.last_y: float | None = None
        self.remainder = 0.0
        self.offset: Point = (0.0, 0.0)
        self.armed = False

    def process(self, points: Sequence[Point], size: tuple[int, int], now: float,
                cfg: Settings, locked: bool) -> Intent:
        obs = observe(points, size, cfg, self.mode, self.started is not None)
        return self.step(obs, now, cfg, locked)

    def step(self, obs: Observation | None, now: float, cfg: Settings,
             locked: bool = False) -> Intent:
        if obs is None:
            self.reset()
            return Intent()
        pose = obs.pose
        enabled = {"move": cfg.mouse, "right": cfg.mouse, "volume": cfg.volume,
                   "scroll": cfg.scroll, "lock": cfg.fist_lock}
        if (locked and pose != "lock") or not enabled.get(pose, cfg.media):
            pose = "idle"
        if pose != self.candidate:
            self.candidate, self.frames = pose, 1
        else:
            self.frames += 1

        if pose != self.mode:
            # Kararsız karelerde önceki komut tekrarlanmaz. Sürükleme hemen bırakılır.
            self.started = self.fist_start = self.last_y = None
            self.dragging = self.armed = False
            self.last_click = float("-inf")
            self.last_target = None
            if self.frames < cfg.debounce:
                return Intent()
            self.mode = pose
            self.right_closed = self.fired = False
            self.remainder = 0.0
            if pose == "lock":
                self.fist_start = now

        if pose == "lock":
            if self.fist_start is None:
                self.fist_start = now
            fraction = clamp((now - self.fist_start) / self.LOCK_SECONDS)
            toggle = fraction >= 1 and not self.fired
            self.fired |= toggle
            return Intent("lock", "toggle" if toggle else "", progress=fraction)
        if pose in MEDIA:
            fire = not self.fired and now - self.last_media >= cfg.media_cooldown
            if fire:
                self.last_media, self.fired = now, True
            return Intent(pose, pose if fire else "")
        if pose == "volume":
            return Intent("volume", "volume", amount=round(100 * clamp((obs.pinch - 0.16) / 1.19)))
        if pose == "scroll":
            if self.last_y is not None:
                dy = (self.last_y - obs.palm_y) / obs.scale
                self.remainder += max(-0.4, min(0.4, dy)) * cfg.scroll_speed
            self.last_y = obs.palm_y
            ticks = int(self.remainder)
            self.remainder -= ticks
            return Intent("scroll", "scroll" if ticks else "", amount=ticks)
        if pose == "right":
            if obs.fingers > 0.34:
                self.right_closed = False
            if not self.right_closed and obs.fingers < 0.22:
                self.right_closed = True
                return Intent("right", "right")
            return Intent("right")
        if pose == "move":
            return self._mouse(obs, now, cfg)
        return Intent()

    def _mouse(self, obs: Observation, now: float, cfg: Settings) -> Intent:
        gap, point = obs.pinch, obs.point
        if self.started is None:
            if gap > cfg.pinch + 0.13:
                self.armed = True
                # Küçük geri açılma hareketleri ikinci tıklamanın hedefini değiştirmez.
                if (now - self.last_click <= cfg.double_delay and self.last_target is not None
                        and dist(self.last_target, point) < 0.055):
                    return Intent("move", frozen=True)
                self.last_click = float("-inf")
                self.last_target = point
                return Intent("move", "move", point)
            if gap <= cfg.pinch and self.armed:
                self.started = now
            return Intent("pinch", frozen=True)
        if gap >= cfg.pinch + 0.08:
            self.started = None
            if self.dragging:
                self.dragging, self.armed = False, False
                self.last_click = float("-inf")
                return Intent("drop", "up")
            double = now - self.last_click <= cfg.double_delay
            self.last_click = float("-inf") if double else now
            gesture = "double" if double else "left"
            return Intent(gesture, gesture, frozen=True)
        if now - self.started >= cfg.drag_delay:
            if not self.dragging:
                target = self.last_target or point
                self.offset = (target[0] - point[0], target[1] - point[1])
                self.dragging = True
                return Intent("drag", "down")
            target = (clamp(point[0] + self.offset[0]), clamp(point[1] + self.offset[1]))
            return Intent("drag", "drag", target)
        return Intent("pinch", frozen=True)
