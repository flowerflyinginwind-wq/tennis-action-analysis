"""Tests for multi-segment motion detection."""

from __future__ import annotations

from app.cv.motion_scan import find_motion_peaks, peak_to_window


def test_find_motion_peaks_detects_multiple_swings():
    fps = 30.0
    indices = list(range(0, 300, 8))
    scores = [0.05] * len(indices)

    for peak in (64, 152, 240):
        idx = indices.index(peak)
        scores[idx] = 1.0
        if idx > 0:
            scores[idx - 1] = 0.6
        if idx < len(scores) - 1:
            scores[idx + 1] = 0.6

    peaks = find_motion_peaks(indices, scores, fps)
    assert len(peaks) == 3
    assert peaks == sorted(peaks)


def test_find_motion_peaks_falls_back_to_global_max():
    indices = [0, 8, 16, 24]
    scores = [0.1, 0.2, 0.5, 0.15]
    peaks = find_motion_peaks(indices, scores, fps=30.0)
    assert peaks == [16]


def test_peak_to_window_bounds():
    start, end = peak_to_window(peak_frame=90, fps=30.0, total_frames=300)
    assert start == 60
    assert end == 135
