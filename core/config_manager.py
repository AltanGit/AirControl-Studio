"""Değişmez ayar anlık görüntüleri ve atomik JSON depolama."""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESOLUTIONS = ("640x480", "960x540", "1280x720", "1920x1080")
HANDS = {"Both": "Her İkisi", "Right": "Sadece Sağ El", "Left": "Sadece Sol El"}
# Alt sınır, üst sınır, adım. Arayüz ve dosya denetimi aynı sınırları kullanır.
RANGES = {
    "margin": (0.04, 0.34, 0.01), "min_cutoff": (0.3, 5.0, 0.1),
    "beta": (0.0, 20.0, 0.1), "deadzone": (0, 24, 1),
    "pinch": (0.12, 0.42, 0.01), "drag_delay": (0.2, 1.0, 0.01),
    "double_delay": (0.20, 0.60, 0.01), "scroll_speed": (1, 40, 1),
    "media_cooldown": (0.3, 4.0, 0.1), "debounce": (1, 10, 1),
}


@dataclass(frozen=True, slots=True)
class Settings:
    cam_index: int = 0
    resolution: str = "1280x720"
    hand: str = "Both"
    preferred_hand: str = "Right"
    skeleton: bool = True
    minimize_to_tray: bool = True
    margin: float = 0.16
    min_cutoff: float = 1.4
    beta: float = 7.0
    deadzone: int = 4
    pinch: float = 0.25
    drag_delay: float = 0.35
    double_delay: float = 0.45
    scroll_speed: int = 12
    media_cooldown: float = 1.2
    debounce: int = 3
    mouse: bool = True
    volume: bool = True
    scroll: bool = True
    media: bool = True
    fist_lock: bool = True

    @classmethod
    def validated(cls, raw: dict[str, Any]) -> Settings:
        data = asdict(cls())
        for key, default in data.items():
            value = raw.get(key, default)
            if key in RANGES or key == "cam_index":
                lo, hi, _ = RANGES.get(key, (0, 99, 1))
                if type(value) in (int, float) and lo <= value <= hi and math.isfinite(value):
                    data[key] = type(default)(value)
            elif isinstance(default, bool) and type(value) is bool:
                data[key] = value
            elif key == "resolution" and value in RESOLUTIONS:
                data[key] = value
            elif key in ("hand", "preferred_hand") and isinstance(value, str) and value in HANDS:
                if key == "hand" or value != "Both":
                    data[key] = value
        if data["hand"] != "Both":
            data["preferred_hand"] = data["hand"]
        return cls(**data)

    def changed(self, **values: Any) -> Settings:
        return self.validated(asdict(replace(self, **values)))


class ConfigManager:
    def __init__(self, path: Path = ROOT / "settings.json") -> None:
        self.path = path
        self.warning = ""

    def load(self) -> Settings:
        self.warning = ""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(raw, dict):
                raise ValueError("JSON nesnesi bekleniyor")
            cfg = Settings.validated(raw)
            if any(raw[k] != v for k, v in asdict(cfg).items() if k in raw):
                self.warning = "Geçersiz ayarlar düzeltildi. Kalibrasyonu kontrol edin."
            return cfg
        except FileNotFoundError:
            return Settings()
        except (ValueError, OSError, RecursionError):
            self.warning = "Ayarlar okunamadı. Varsayılan değerlerle başlatıldı."
            return Settings()

    def save(self, cfg: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", dir=self.path.parent, encoding="utf-8",
                                suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            try:
                json.dump(asdict(cfg), handle, ensure_ascii=False, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException:
                handle.close()
                temp.unlink(missing_ok=True)
                raise
        try:
            temp.replace(self.path)
        finally:
            temp.unlink(missing_ok=True)
