"""Ekran boyutundan bağımsız iki boyutlu One Euro filtresi."""
from __future__ import annotations

from math import dist, hypot, pi

Point = tuple[float, float]


def clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def mix(old: Point, new: Point, alpha: float) -> Point:
    return (old[0] + alpha * (new[0] - old[0]), old[1] + alpha * (new[1] - old[1]))


def alpha(cutoff: float, dt: float) -> float:
    r = 2 * pi * cutoff * dt
    return r / (1.0 + r)


class OneEuro2D:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.time: float | None = None
        self.raw = self.filtered = self.velocity = (0.0, 0.0)
        self.sent: tuple[int, int] | None = None

    def update(self, point: Point, now: float, min_cutoff: float, beta: float) -> Point:
        if self.time is None or now - self.time > 0.35 or now <= self.time:
            self.filtered = point
            self.velocity = (0.0, 0.0)
        else:
            dt = max(now - self.time, 1e-4)
            v = ((point[0] - self.raw[0]) / dt, (point[1] - self.raw[1]) / dt)
            self.velocity = mix(self.velocity, v, alpha(1.0, dt))
            cutoff = min_cutoff + beta * hypot(*self.velocity)
            self.filtered = mix(self.filtered, point, alpha(cutoff, dt))
        self.raw, self.time = point, now
        return self.filtered

    def pixel(self, point: Point, now: float, size: tuple[int, int],
              min_cutoff: float, beta: float, deadzone: int) -> tuple[int, int] | None:
        x, y = self.update(point, now, min_cutoff, beta)
        pixel = (round(clamp(x) * (size[0] - 1)), round(clamp(y) * (size[1] - 1)))
        if self.sent is not None and dist(pixel, self.sent) <= deadzone:
            return None
        self.sent = pixel
        return pixel
