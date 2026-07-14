"""Biomechanics angle and metric calculations."""

from __future__ import annotations

import math
from typing import Optional

import numpy as np

from app.cv.pose import (
    LEFT_ANKLE,
    LEFT_HIP,
    LEFT_SHOULDER,
    LEFT_WRIST,
    RIGHT_ANKLE,
    RIGHT_HIP,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
    VISIBILITY_THRESHOLD,
    wrist_speed_series,
)
from app.models.schemas import (
    BiomechanicsMetrics,
    DominantHand,
    PoseFrame,
    PoseSequence,
    StrokePhases,
)


def _visible(lm) -> bool:
    return lm.visibility >= VISIBILITY_THRESHOLD


def _angle_deg(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])
    dot = ba[0] * bc[0] + ba[1] * bc[1]
    mag_ba = math.hypot(*ba)
    mag_bc = math.hypot(*bc)
    if mag_ba == 0 or mag_bc == 0:
        return 0.0
    cos_angle = max(-1.0, min(1.0, dot / (mag_ba * mag_bc)))
    return math.degrees(math.acos(cos_angle))


def _hip_line_angle(frame: PoseFrame) -> float:
    lm = frame.landmarks
    left = (lm[LEFT_HIP].x, lm[LEFT_HIP].y)
    right = (lm[RIGHT_HIP].x, lm[RIGHT_HIP].y)
    return math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))


def _shoulder_line_angle(frame: PoseFrame) -> float:
    lm = frame.landmarks
    left = (lm[LEFT_SHOULDER].x, lm[LEFT_SHOULDER].y)
    right = (lm[RIGHT_SHOULDER].x, lm[RIGHT_SHOULDER].y)
    return math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))


def _wrist_idx(hand: DominantHand) -> int:
    return RIGHT_WRIST if hand == DominantHand.right else LEFT_WRIST


def _hip_center(frame: PoseFrame) -> tuple[float, float]:
    lm = frame.landmarks
    return (
        (lm[LEFT_HIP].x + lm[RIGHT_HIP].x) / 2,
        (lm[LEFT_HIP].y + lm[RIGHT_HIP].y) / 2,
    )


def _shoulder_center(frame: PoseFrame) -> tuple[float, float]:
    lm = frame.landmarks
    return (
        (lm[LEFT_SHOULDER].x + lm[RIGHT_SHOULDER].x) / 2,
        (lm[LEFT_SHOULDER].y + lm[RIGHT_SHOULDER].y) / 2,
    )


def _ankle_width(frame: PoseFrame) -> float:
    lm = frame.landmarks
    return abs(lm[RIGHT_ANKLE].x - lm[LEFT_ANKLE].x)


def _classify_swing_path(
    sequence: PoseSequence,
    phases: StrokePhases,
    hand: DominantHand,
) -> str:
    wrist = _wrist_idx(hand)
    start = max(phases.backswing, 0)
    end = min(phases.follow_through, len(sequence.frames) - 1)
    if end <= start:
        return "unknown"

    ys = [sequence.frames[i].landmarks[wrist].y for i in range(start, end + 1)]
    xs = [sequence.frames[i].landmarks[wrist].x for i in range(start, end + 1)]
    slope = np.polyfit(xs, ys, 1)[0] if len(xs) > 2 else 0.0

    if slope < -0.35:
        return "topspin"
    if slope > 0.2:
        return "slice"
    return "flat"


def compute_metrics(
    sequence: PoseSequence,
    phases: StrokePhases,
    dominant_hand: DominantHand,
) -> BiomechanicsMetrics:
    prep_frame = sequence.frames[phases.prep]
    contact_frame = sequence.frames[phases.contact]
    follow_frame = sequence.frames[phases.follow_through]

    hip_prep = _hip_line_angle(prep_frame)
    hip_contact = _hip_line_angle(contact_frame)
    hip_rotation = abs(hip_contact - hip_prep)
    if hip_rotation > 180:
        hip_rotation = 360 - hip_rotation

    shoulder_prep = _shoulder_line_angle(prep_frame)
    shoulder_contact = _shoulder_line_angle(contact_frame)
    shoulder_turn = abs(shoulder_contact - shoulder_prep)
    if shoulder_turn > 180:
        shoulder_turn = 360 - shoulder_turn

    unit_turn = min(1.0, (hip_rotation / 60.0 + shoulder_turn / 90.0) / 2)

    wrist = _wrist_idx(dominant_hand)
    hip_x, _ = _hip_center(contact_frame)
    wrist_x = contact_frame.landmarks[wrist].x
    contact_forward = wrist_x - hip_x

    nose_y = contact_frame.landmarks[0].y
    ankle_y = (
        contact_frame.landmarks[LEFT_ANKLE].y + contact_frame.landmarks[RIGHT_ANKLE].y
    ) / 2
    height_est = max(ankle_y - nose_y, 0.1)
    contact_height = (ankle_y - contact_frame.landmarks[wrist].y) / height_est

    follow_wrist_y = follow_frame.landmarks[wrist].y
    follow_height = (ankle_y - follow_wrist_y) / height_est

    prep_hip_x, _ = _hip_center(prep_frame)
    contact_hip_x, _ = _hip_center(contact_frame)
    weight_transfer = max(0.0, min(1.0, (contact_hip_x - prep_hip_x) * 4 + 0.5))

    stance_width = _ankle_width(prep_frame)
    speeds = wrist_speed_series(sequence, dominant_hand.value)
    wrist_peak = float(max(speeds)) if speeds else 0.0

    swing_path = _classify_swing_path(sequence, phases, dominant_hand)

    return BiomechanicsMetrics(
        hip_rotation_deg=round(hip_rotation, 2),
        shoulder_turn_deg=round(shoulder_turn, 2),
        unit_turn_score=round(unit_turn, 3),
        contact_point_forward=round(contact_forward, 3),
        contact_height_ratio=round(contact_height, 3),
        swing_path_type=swing_path,
        follow_through_height=round(follow_height, 3),
        weight_transfer_score=round(weight_transfer, 3),
        stance_width_ratio=round(stance_width * 3, 3),
        wrist_speed_peak=round(wrist_peak, 3),
    )
