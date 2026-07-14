"""Verify MediaPipe timestamp handling across consecutive extractions."""

from __future__ import annotations

import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TESTS))

from app.cv.pose import extract_pose_sequence
from generate_sample_video import generate_test_video


def test_consecutive_extractions_do_not_raise_timestamp_error():
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "forehand.mp4"
        generate_test_video(str(video))
        for _ in range(3):
            seq = extract_pose_sequence(str(video))
            assert len(seq.frames) > 0


def test_parallel_extractions_do_not_raise_timestamp_error():
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "forehand.mp4"
        generate_test_video(str(video))

        def run_once() -> int:
            return len(extract_pose_sequence(str(video)).frames)

        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: run_once(), range(3)))

        assert all(count > 0 for count in results)
