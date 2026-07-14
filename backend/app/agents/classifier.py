"""Stroke classifier: forehand, backhand, and serve."""

from __future__ import annotations

from app.cv.pose import wrist_speed_series
from app.models.schemas import (
    BackhandStyle,
    DominantHand,
    PoseSequence,
    StrokeClassification,
    StrokePhases,
    StrokeType,
)


def _find_contact_frame(speeds: list[float]) -> int:
    if not speeds:
        return 0
    start = min(5, len(speeds) - 1)
    window = speeds[start:]
    peak_local = max(range(len(window)), key=lambda i: window[i])
    return start + peak_local


def _forehand_phase_windows(contact: int, total: int) -> StrokePhases:
    prep = max(0, contact - int(total * 0.35))
    backswing = max(0, contact - int(total * 0.15))
    follow = min(total - 1, contact + int(total * 0.2))
    return StrokePhases(prep=prep, backswing=backswing, contact=contact, follow_through=follow)


def _serve_phase_windows(contact: int, total: int) -> StrokePhases:
    prep = max(0, contact - int(total * 0.45))
    backswing = max(0, contact - int(total * 0.2))
    follow = min(total - 1, contact + int(total * 0.15))
    return StrokePhases(prep=prep, backswing=backswing, contact=contact, follow_through=follow)


def _is_forehand_like(sequence: PoseSequence, contact: int, hand: DominantHand) -> tuple[bool, float]:
    if contact <= 0 or contact >= len(sequence.frames) - 1:
        return False, 0.0

    prep = sequence.frames[max(0, contact - 10)]
    contact_frame = sequence.frames[contact]

    from app.cv.angles import _hip_line_angle, _shoulder_line_angle

    hip_delta = abs(_hip_line_angle(contact_frame) - _hip_line_angle(prep))
    shoulder_delta = abs(_shoulder_line_angle(contact_frame) - _shoulder_line_angle(prep))

    wrist_idx = 15 if hand == DominantHand.right else 16
    wrist_x_move = contact_frame.landmarks[wrist_idx].x - prep.landmarks[wrist_idx].x

    score = 0.0
    if hip_delta > 4:
        score += 0.3
    if shoulder_delta > 6:
        score += 0.3
    if abs(wrist_x_move) > 0.015:
        score += 0.25
    peak_speed = max(wrist_speed_series(sequence, hand.value)) if sequence.frames else 0.0
    if peak_speed > 0.01:
        score += 0.15

    return score >= 0.45, round(min(score, 1.0), 2)


def _is_backhand_like(sequence: PoseSequence, contact: int, hand: DominantHand) -> tuple[bool, float]:
    if contact <= 0 or contact >= len(sequence.frames) - 1:
        return False, 0.0

    prep = sequence.frames[max(0, contact - 10)]
    contact_frame = sequence.frames[contact]

    from app.cv.angles import _hip_line_angle, _shoulder_line_angle

    hip_delta = abs(_hip_line_angle(contact_frame) - _hip_line_angle(prep))
    shoulder_delta = abs(_shoulder_line_angle(contact_frame) - _shoulder_line_angle(prep))

    wrist_idx = 15 if hand == DominantHand.right else 16
    shoulder_idx = 12 if hand == DominantHand.right else 11
    wrist_x = contact_frame.landmarks[wrist_idx].x
    shoulder_x = contact_frame.landmarks[shoulder_idx].x

    # One-handed backhand: dominant wrist crosses toward the off side at contact.
    across_body = (
        (hand == DominantHand.right and wrist_x < shoulder_x - 0.01)
        or (hand == DominantHand.left and wrist_x > shoulder_x + 0.01)
    )

    score = 0.0
    if hip_delta > 3:
        score += 0.25
    if shoulder_delta > 5:
        score += 0.25
    if across_body:
        score += 0.35
    peak_speed = max(wrist_speed_series(sequence, hand.value)) if sequence.frames else 0.0
    if peak_speed > 0.01:
        score += 0.15

    return score >= 0.45, round(min(score, 1.0), 2)


def _is_serve_like(sequence: PoseSequence, contact: int, hand: DominantHand) -> tuple[bool, float]:
    if contact <= 0 or contact >= len(sequence.frames) - 1:
        return False, 0.0

    contact_frame = sequence.frames[contact]
    prep = sequence.frames[max(0, contact - 8)]
    wrist = 15 if hand == DominantHand.right else 16
    off_wrist = 16 if hand == DominantHand.right else 15

    shoulder_y = (contact_frame.landmarks[11].y + contact_frame.landmarks[12].y) / 2
    wrist_y = contact_frame.landmarks[wrist].y
    overhead = shoulder_y - wrist_y > 0.02

    toss_arm_up = prep.landmarks[off_wrist].y < prep.landmarks[0].y + 0.05
    peak_speed = max(wrist_speed_series(sequence, hand.value)) if sequence.frames else 0.0

    score = 0.0
    if overhead:
        score += 0.45
    if toss_arm_up:
        score += 0.25
    if peak_speed > 0.01:
        score += 0.2

    return score >= 0.45, round(min(score, 1.0), 2)


def _is_two_handed_backhand_like(
    sequence: PoseSequence, contact: int, hand: DominantHand
) -> tuple[bool, float]:
    if contact <= 0 or contact >= len(sequence.frames) - 1:
        return False, 0.0

    import math

    from app.cv.angles import _hip_line_angle, _shoulder_line_angle

    prep = sequence.frames[max(0, contact - 10)]
    contact_frame = sequence.frames[contact]
    dom = 15 if hand == DominantHand.right else 16
    off = 16 if hand == DominantHand.right else 15

    prep_dist = math.hypot(
        prep.landmarks[dom].x - prep.landmarks[off].x,
        prep.landmarks[dom].y - prep.landmarks[off].y,
    )
    contact_dist = math.hypot(
        contact_frame.landmarks[dom].x - contact_frame.landmarks[off].x,
        contact_frame.landmarks[dom].y - contact_frame.landmarks[off].y,
    )

    hip_delta = abs(_hip_line_angle(contact_frame) - _hip_line_angle(prep))
    shoulder_delta = abs(_shoulder_line_angle(contact_frame) - _shoulder_line_angle(prep))
    peak_speed = max(wrist_speed_series(sequence, hand.value)) if sequence.frames else 0.0

    score = 0.0
    if contact_dist < 0.22:
        score += 0.4
    if prep_dist < 0.28:
        score += 0.2
    if hip_delta > 3:
        score += 0.15
    if shoulder_delta > 5:
        score += 0.15
    if peak_speed > 0.01:
        score += 0.1

    return score >= 0.45, round(min(score, 1.0), 2)


def _classify_forehand(sequence: PoseSequence, dominant_hand: DominantHand) -> StrokeClassification:
    speeds = wrist_speed_series(sequence, dominant_hand.value)
    contact = _find_contact_frame(speeds)
    phases = _forehand_phase_windows(contact, len(sequence.frames))

    is_forehand, confidence = _is_forehand_like(sequence, contact, dominant_hand)
    speeds_peak = max(speeds) if speeds else 0.0

    if not is_forehand and speeds_peak > 0.02 and contact > 0:
        is_forehand = True
        confidence = max(confidence, 0.5)

    if not is_forehand:
        return StrokeClassification(
            stroke="unknown",
            dominant_hand=dominant_hand,
            contact_frame=contact,
            confidence=confidence,
            message="未能可靠识别为正手挥拍，请使用正侧方角度重新录制。",
        )

    return StrokeClassification(
        stroke="forehand",
        dominant_hand=dominant_hand,
        phases=phases,
        contact_frame=contact,
        confidence=confidence,
        message="识别为正手击球。",
    )


def _classify_backhand(
    sequence: PoseSequence,
    dominant_hand: DominantHand,
    backhand_style: BackhandStyle = BackhandStyle.one_handed,
) -> StrokeClassification:
    speeds = wrist_speed_series(sequence, dominant_hand.value)
    contact = _find_contact_frame(speeds)
    phases = _forehand_phase_windows(contact, len(sequence.frames))

    if backhand_style == BackhandStyle.two_handed:
        is_backhand, confidence = _is_two_handed_backhand_like(sequence, contact, dominant_hand)
        label = "双手反手"
    else:
        is_backhand, confidence = _is_backhand_like(sequence, contact, dominant_hand)
        label = "反手"

    speeds_peak = max(speeds) if speeds else 0.0

    if not is_backhand and speeds_peak > 0.02 and contact > 0:
        is_backhand = True
        confidence = max(confidence, 0.48)

    if not is_backhand:
        hint = (
            "未能可靠识别为双手反手，请保证双手与球拍同框。"
            if backhand_style == BackhandStyle.two_handed
            else "未能可靠识别为反手挥拍，请站在反手侧正侧方重新录制。"
        )
        return StrokeClassification(
            stroke="unknown",
            dominant_hand=dominant_hand,
            contact_frame=contact,
            confidence=confidence,
            message=hint,
        )

    return StrokeClassification(
        stroke="backhand",
        dominant_hand=dominant_hand,
        phases=phases,
        contact_frame=contact,
        confidence=confidence,
        message=f"识别为{label}击球。",
    )


def _classify_serve(sequence: PoseSequence, dominant_hand: DominantHand) -> StrokeClassification:
    speeds = wrist_speed_series(sequence, dominant_hand.value)
    contact = _find_contact_frame(speeds)
    phases = _serve_phase_windows(contact, len(sequence.frames))

    is_serve, confidence = _is_serve_like(sequence, contact, dominant_hand)
    speeds_peak = max(speeds) if speeds else 0.0

    if not is_serve and speeds_peak > 0.015 and contact > 0:
        is_serve = True
        confidence = max(confidence, 0.45)

    if not is_serve:
        return StrokeClassification(
            stroke="unknown",
            dominant_hand=dominant_hand,
            contact_frame=contact,
            confidence=confidence,
            message="未能可靠识别为发球动作，请使用侧面拍摄完整抛球与击球。",
        )

    return StrokeClassification(
        stroke="serve",
        dominant_hand=dominant_hand,
        phases=phases,
        contact_frame=contact,
        confidence=confidence,
        message="识别为发球动作。",
    )


def classify_stroke(
    sequence: PoseSequence,
    dominant_hand: DominantHand = DominantHand.right,
    stroke_type: StrokeType = StrokeType.forehand,
    backhand_style: BackhandStyle = BackhandStyle.one_handed,
) -> StrokeClassification:
    if stroke_type == StrokeType.serve:
        return _classify_serve(sequence, dominant_hand)
    if stroke_type == StrokeType.backhand:
        return _classify_backhand(sequence, dominant_hand, backhand_style)
    return _classify_forehand(sequence, dominant_hand)


def guess_stroke_type(
    sequence: PoseSequence,
    dominant_hand: DominantHand = DominantHand.right,
) -> tuple[StrokeType, float]:
    """Try all stroke types and return the best match for segment preview."""
    best_stroke = StrokeType.forehand
    best_conf = 0.0

    for stroke_type in (StrokeType.forehand, StrokeType.backhand, StrokeType.serve):
        result = classify_stroke(sequence, dominant_hand, stroke_type)
        if result.stroke == "unknown":
            continue
        if result.confidence > best_conf:
            best_conf = result.confidence
            best_stroke = StrokeType(result.stroke)

    if best_conf <= 0:
        return StrokeType.forehand, 0.3
    return best_stroke, best_conf
