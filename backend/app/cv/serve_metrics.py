"""Serve-specific biomechanics metrics."""

from __future__ import annotations

from app.cv.pose import (
    LEFT_ANKLE,
    LEFT_HIP,
    LEFT_SHOULDER,
    LEFT_WRIST,
    RIGHT_ANKLE,
    RIGHT_HIP,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
    wrist_speed_series,
)
from app.models.schemas import BiomechanicsMetrics, DominantHand, PoseSequence, StrokePhases


def _wrist_idx(hand: DominantHand) -> int:
    return RIGHT_WRIST if hand == DominantHand.right else LEFT_WRIST


def _off_wrist_idx(hand: DominantHand) -> int:
    return LEFT_WRIST if hand == DominantHand.right else RIGHT_WRIST


def compute_serve_metrics(
    sequence: PoseSequence,
    phases: StrokePhases,
    dominant_hand: DominantHand,
) -> BiomechanicsMetrics:
    prep = sequence.frames[phases.prep]
    contact = sequence.frames[phases.contact]
    follow = sequence.frames[phases.follow_through]

    wrist = _wrist_idx(dominant_hand)
    off_wrist = _off_wrist_idx(dominant_hand)

    nose_y = contact.landmarks[0].y
    ankle_y = (contact.landmarks[LEFT_ANKLE].y + contact.landmarks[RIGHT_ANKLE].y) / 2
    body_h = max(ankle_y - nose_y, 0.1)

    # Toss arm height at prep (non-dominant wrist relative to head)
    toss_height = (nose_y - prep.landmarks[off_wrist].y) / body_h
    toss_height = max(0.0, min(1.2, toss_height))

    # Knee bend: hip center drops from prep to backswing
    prep_hip_y = (prep.landmarks[LEFT_HIP].y + prep.landmarks[RIGHT_HIP].y) / 2
    backswing = sequence.frames[phases.backswing]
    back_hip_y = (backswing.landmarks[LEFT_HIP].y + backswing.landmarks[RIGHT_HIP].y) / 2
    knee_bend = max(0.0, min(1.0, (back_hip_y - prep_hip_y) * 5 + 0.3))

    # Overhead contact: wrist above shoulder at contact (lower y = higher on screen)
    shoulder_y = (contact.landmarks[LEFT_SHOULDER].y + contact.landmarks[RIGHT_SHOULDER].y) / 2
    wrist_y = contact.landmarks[wrist].y
    overhead = max(0.0, min(1.0, (shoulder_y - wrist_y) * 4 + 0.4))

    follow_wrist_y = follow.landmarks[wrist].y
    follow_height = (ankle_y - follow_wrist_y) / body_h

    prep_hip_x = (prep.landmarks[LEFT_HIP].x + prep.landmarks[RIGHT_HIP].x) / 2
    contact_hip_x = (contact.landmarks[LEFT_HIP].x + contact.landmarks[RIGHT_HIP].x) / 2
    weight_transfer = max(0.0, min(1.0, (contact_hip_x - prep_hip_x) * 3 + 0.45))

    speeds = wrist_speed_series(sequence, dominant_hand.value)
    wrist_peak = float(max(speeds)) if speeds else 0.0

    ankle_w = abs(prep.landmarks[RIGHT_ANKLE].x - prep.landmarks[LEFT_ANKLE].x)

    return BiomechanicsMetrics(
        hip_rotation_deg=round(knee_bend * 60, 2),
        shoulder_turn_deg=round(overhead * 90, 2),
        unit_turn_score=round(knee_bend, 3),
        contact_point_forward=round(toss_height - 0.6, 3),
        contact_height_ratio=round(toss_height, 3),
        swing_path_type="unknown",
        follow_through_height=round(follow_height, 3),
        weight_transfer_score=round(weight_transfer, 3),
        stance_width_ratio=round(ankle_w * 3, 3),
        wrist_speed_peak=round(wrist_peak, 3),
    )
