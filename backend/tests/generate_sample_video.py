"""Generate a synthetic stick-figure forehand video for pipeline testing."""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np


def generate_test_video(output_path: str, frames: int = 90, width: int = 640, height: int = 480) -> str:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, 30.0, (width, height))

    for i in range(frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        t = i / frames

        # Simple animated stick figure simulating forehand
        cx = int(width * (0.35 + 0.25 * t))
        cy = int(height * 0.55)
        shoulder_rot = math.sin(t * math.pi) * 0.4

        # Body
        cv2.line(frame, (cx, cy - 80), (cx, cy + 60), (220, 220, 220), 3)
        cv2.circle(frame, (cx, cy - 95), 18, (220, 220, 220), -1)

        # Arms swing
        arm_angle = -math.pi / 2 + shoulder_rot
        wx = int(cx + 70 * math.cos(arm_angle))
        wy = int(cy - 20 + 70 * math.sin(arm_angle))
        cv2.line(frame, (cx, cy - 20), (wx, wy), (100, 200, 255), 4)

        # Legs
        cv2.line(frame, (cx, cy + 60), (cx - 25, cy + 140), (180, 180, 180), 3)
        cv2.line(frame, (cx, cy + 60), (cx + 30, cy + 140), (180, 180, 180), 3)

        writer.write(frame)

    writer.release()
    return str(out)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    path = root / "samples" / "synthetic_forehand.mp4"
    print(generate_test_video(str(path)))
