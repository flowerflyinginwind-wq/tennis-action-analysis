"""Motion-based swing segment detection across a full video."""

from __future__ import annotations

import cv2
import numpy as np

SCAN_STRIDE = 8
SCAN_WIDTH = 280
MAX_SCAN_SECONDS = 45
MIN_PEAK_GAP_SEC = 1.5
PEAK_THRESHOLD_RATIO = 0.35
MAX_SEGMENTS = 8


def _resize_scan_frame(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    scan_h = max(1, int(SCAN_WIDTH * h / w))
    return cv2.resize(frame, (SCAN_WIDTH, scan_h), interpolation=cv2.INTER_AREA)


def scan_motion_profile(
    cap: cv2.VideoCapture,
    fps: float,
    max_seconds: float = MAX_SCAN_SECONDS,
) -> tuple[list[int], list[float], int]:
    """Return frame indices, motion scores, and last scanned frame index."""
    max_source = int(fps * max_seconds)
    scores: list[float] = []
    indices: list[int] = []

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    prev_gray: np.ndarray | None = None
    read_index = 0

    while read_index < max_source:
        if read_index % SCAN_STRIDE != 0:
            if not cap.grab():
                break
            read_index += 1
            continue

        ok, frame = cap.read()
        if not ok:
            break

        gray = cv2.cvtColor(_resize_scan_frame(frame), cv2.COLOR_BGR2GRAY)
        if prev_gray is not None:
            diff = cv2.absdiff(gray, prev_gray)
            scores.append(float(diff.mean()))
            indices.append(read_index)

        prev_gray = gray
        read_index += 1

    return indices, scores, read_index


def _local_maxima(indices: list[int], scores: list[float], threshold: float) -> list[tuple[int, float]]:
    peaks: list[tuple[int, float]] = []
    for i in range(len(scores)):
        left = scores[i - 1] if i > 0 else scores[i]
        right = scores[i + 1] if i < len(scores) - 1 else scores[i]
        if scores[i] >= threshold and scores[i] >= left and scores[i] >= right:
            peaks.append((indices[i], scores[i]))
    return peaks


def _nms_peaks(peaks: list[tuple[int, float]], min_gap_frames: int) -> list[int]:
    ordered = sorted(peaks, key=lambda item: item[1], reverse=True)
    kept: list[int] = []
    for frame, _score in ordered:
        if all(abs(frame - existing) >= min_gap_frames for existing in kept):
            kept.append(frame)
    return sorted(kept)


def find_motion_peaks(
    indices: list[int],
    scores: list[float],
    fps: float,
    *,
    min_gap_sec: float = MIN_PEAK_GAP_SEC,
    threshold_ratio: float = PEAK_THRESHOLD_RATIO,
    max_peaks: int = MAX_SEGMENTS,
) -> list[int]:
    if not scores or not indices:
        return [0]

    max_score = max(scores)
    threshold = max_score * threshold_ratio
    min_gap_frames = max(1, int(fps * min_gap_sec))

    peaks = _local_maxima(indices, scores, threshold)
    if not peaks:
        peak_idx = int(np.argmax(scores))
        return [indices[peak_idx]]

    kept = _nms_peaks(peaks, min_gap_frames)
    return kept[:max_peaks]


def peak_to_window(peak_frame: int, fps: float, total_frames: int) -> tuple[int, int]:
    start = max(0, peak_frame - int(fps * 1.0))
    end = min(total_frames, peak_frame + int(fps * 1.5))
    if end <= start:
        end = min(total_frames, start + int(fps * 3))
    return start, end
