"""Perception agent: extract pose sequence from video."""

from __future__ import annotations

from app.cv.pose import check_video_quality, extract_pose_sequence
from app.models.schemas import PoseSequence, QualityCheck


def run_perception(
    video_path: str,
    frame_window: tuple[int, int] | None = None,
) -> tuple[PoseSequence, QualityCheck]:
    sequence = extract_pose_sequence(video_path, frame_window=frame_window)
    quality = check_video_quality(sequence)
    return sequence, quality
