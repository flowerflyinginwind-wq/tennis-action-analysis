"""Draw pose landmarks on video frames."""

from __future__ import annotations

import cv2
import numpy as np

from app.models.schemas import Landmark

# Simplified MediaPipe pose connections for overlay
_CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24), (23, 25), (25, 27), (24, 26), (26, 28),
    (0, 11), (0, 12),
]


def draw_landmarks_on_frame(
    frame_bgr: np.ndarray,
    landmarks: list[Landmark],
    min_visibility: float = 0.4,
) -> np.ndarray:
    out = frame_bgr.copy()
    h, w = out.shape[:2]
    points: list[tuple[int, int] | None] = []

    for lm in landmarks:
        if lm.visibility < min_visibility:
            points.append(None)
            continue
        points.append((int(lm.x * w), int(lm.y * h)))

    for a, b in _CONNECTIONS:
        if a >= len(points) or b >= len(points):
            continue
        pa, pb = points[a], points[b]
        if pa and pb:
            cv2.line(out, pa, pb, (62, 207, 142), 2, cv2.LINE_AA)

    for pt in points:
        if pt:
            cv2.circle(out, pt, 4, (126, 231, 184), -1, cv2.LINE_AA)
            cv2.circle(out, pt, 4, (6, 32, 21), 1, cv2.LINE_AA)

    return out
