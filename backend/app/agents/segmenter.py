"""Detect multiple swing segments and classify each stroke type."""

from __future__ import annotations

import cv2

from app.agents.classifier import guess_stroke_type
from app.cv.motion_scan import find_motion_peaks, peak_to_window, scan_motion_profile
from app.cv.pose import extract_pose_sequence
from app.models.schemas import DominantHand, StrokeType, VideoSegment

STROKE_LABELS = {
    StrokeType.forehand: "正手",
    StrokeType.backhand: "反手",
    StrokeType.serve: "发球",
}

SCAN_MAX_FRAMES = 18


def scan_video_segments(
    video_path: str,
    dominant_hand: DominantHand = DominantHand.right,
) -> tuple[float, list[VideoSegment]]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Unable to open video file")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if fps <= 0:
        fps = 30.0

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration_sec = total_frames / fps if total_frames > 0 else 0.0

    indices, scores, scanned_end = scan_motion_profile(cap, fps)
    if total_frames <= 0:
        total_frames = scanned_end

    peak_frames = find_motion_peaks(indices, scores, fps)
    cap.release()

    segments: list[VideoSegment] = []
    for index, peak_frame in enumerate(peak_frames):
        start_frame, end_frame = peak_to_window(peak_frame, fps, total_frames)
        try:
            sequence = extract_pose_sequence(
                video_path,
                frame_window=(start_frame, end_frame),
                max_frames=SCAN_MAX_FRAMES,
            )
            stroke, confidence = guess_stroke_type(sequence, dominant_hand)
        except ValueError:
            stroke = StrokeType.forehand
            confidence = 0.3

        segments.append(
            VideoSegment(
                index=index,
                start_frame=start_frame,
                end_frame=end_frame,
                start_sec=round(start_frame / fps, 2),
                end_sec=round(end_frame / fps, 2),
                peak_sec=round(peak_frame / fps, 2),
                suggested_stroke=stroke.value,
                stroke_label=STROKE_LABELS.get(stroke, "未知"),
                confidence=round(confidence, 2),
            )
        )

    if not segments:
        end_frame = min(total_frames, int(fps * 4)) if total_frames > 0 else int(fps * 4)
        segments.append(
            VideoSegment(
                index=0,
                start_frame=0,
                end_frame=end_frame,
                start_sec=0.0,
                end_sec=round(end_frame / fps, 2),
                peak_sec=0.0,
                suggested_stroke=StrokeType.forehand.value,
                stroke_label=STROKE_LABELS[StrokeType.forehand],
                confidence=0.3,
            )
        )

    if duration_sec <= 0 and segments:
        duration_sec = segments[-1].end_sec

    return duration_sec, segments
