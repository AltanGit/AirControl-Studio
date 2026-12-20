"""MediaPipe Tasks VIDEO oturumu, el seçimi ve önizleme katmanı."""
from __future__ import annotations

from dataclasses import dataclass
from math import dist
from pathlib import Path

import cv2
import numpy as np

from core.config_manager import Settings
from core.filters import Point
from core.gesture_classifier import Intent

EDGES = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 9), (9, 13), (13, 17), (17, 0),
         *((i, i + 1) for root in (5, 9, 13, 17) for i in range(root, root + 3)))


@dataclass(frozen=True, slots=True)
class Hand:
    points: tuple[Point, ...]
    side: str
    confidence: float

    @property
    def scale(self) -> float:
        return max(dist(self.points[0], self.points[9]), 1e-6)


class HandTracker:
    def __init__(self, model: Path) -> None:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self.mp = mp
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model.read_bytes()),
            running_mode=vision.RunningMode.VIDEO, num_hands=2,
            min_hand_detection_confidence=0.60, min_hand_presence_confidence=0.55,
            min_tracking_confidence=0.55)
        self.detector = vision.HandLandmarker.create_from_options(options)
        self.timestamp = -1
        self.previous: Hand | None = None

    def select(self, hands: list[Hand], side: str) -> tuple[Hand | None, bool]:
        choices = [h for h in hands if side == "Both" or h.side == side]
        old = self.previous
        if not choices:
            self.previous = None
            return None, old is not None

        def score(h: Hand) -> float:
            if old is None:
                return h.confidence
            return (h.confidence + (h.side == old.side)
                    - dist(h.points[0], old.points[0]) / old.scale)

        hand = max(choices, key=score)
        changed = (old is None or old.side != hand.side or
                   dist(hand.points[0], old.points[0]) / old.scale > 1.5)
        self.previous = hand
        return hand, changed

    def detect(self, frame: np.ndarray, now: float, side: str) -> tuple[Hand | None, bool]:
        # Görüntü çıkarım öncesinde aynalanır. Ekran yönleri ile el etiketleri tutarlıdır.
        height, width = frame.shape[:2]
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                              data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        self.timestamp = max(self.timestamp + 1, int(now * 1000))
        result = self.detector.detect_for_video(image, self.timestamp)
        hands = [Hand(tuple((p.x * width, p.y * height) for p in landmarks),
                      labels[0].category_name, labels[0].score)
                 for landmarks, labels in zip(result.hand_landmarks, result.handedness)
                 if labels and len(landmarks) == 21]
        return self.select(hands, side)

    def close(self) -> None:
        self.detector.close()


def draw_overlay(frame: np.ndarray, hand: Hand | None, intent: Intent, cfg: Settings) -> None:
    h, w = frame.shape[:2]
    a, b = round(cfg.margin * w), round(cfg.margin * h)
    mint, white, amber = (182, 229, 67), (249, 249, 246), (64, 194, 255)
    color = amber if intent.frozen else mint
    cv2.rectangle(frame, (a, b), (w - a, h - b), (132, 144, 110), 1, cv2.LINE_AA)
    for x, sx in ((a, 1), (w - a, -1)):
        for y, sy in ((b, 1), (h - b, -1)):
            cv2.line(frame, (x, y), (x + 18 * sx, y), color, 3, cv2.LINE_AA)
            cv2.line(frame, (x, y), (x, y + 18 * sy), color, 3, cv2.LINE_AA)
    if hand is None:
        return
    pts = [(round(x), round(y)) for x, y in hand.points]
    if cfg.skeleton:
        for start, end in EDGES:
            cv2.line(frame, pts[start], pts[end], mint, 2, cv2.LINE_AA)
        for point in pts:
            cv2.circle(frame, point, 4, (45, 31, 12), -1, cv2.LINE_AA)
            cv2.circle(frame, point, 3, white, -1, cv2.LINE_AA)
    if intent.gesture in ("move", "pinch", "drag", "volume", "right", "left", "double"):
        other = 12 if intent.gesture == "right" else 4
        cv2.line(frame, pts[8], pts[other], amber, 2, cv2.LINE_AA)
        for i in (8, other):
            cv2.circle(frame, pts[i], 8, color, 2, cv2.LINE_AA)
