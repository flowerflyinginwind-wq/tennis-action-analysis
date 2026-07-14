"""Two-handed backhand biomechanics helpers."""

from __future__ import annotations

import math

from app.cv.angles import compute_metrics
from app.cv.pose import LEFT_WRIST, RIGHT_WRIST
from app.models.schemas import BiomechanicsMetrics, DominantHand, PoseSequence, StrokePhases


def _wrist_indices(hand: DominantHand) -> tuple[int, int]:
    if hand == DominantHand.right:
        return RIGHT_WRIST, LEFT_WRIST
    return LEFT_WRIST, RIGHT_WRIST


def _wrist_distance(frame, a: int, b: int) -> float:
    la, lb = frame.landmarks[a], frame.landmarks[b]
    return math.hypot(la.x - lb.x, la.y - lb.y)


def compute_two_handed_backhand_metrics(
    sequence: PoseSequence,
    phases: StrokePhases,
    dominant_hand: DominantHand,
) -> BiomechanicsMetrics:
    base = compute_metrics(sequence, phases, dominant_hand)
    dom, off = _wrist_indices(dominant_hand)

    prep = sequence.frames[phases.prep]
    contact = sequence.frames[phases.contact]

    prep_dist = _wrist_distance(prep, dom, off)
    contact_dist = _wrist_distance(contact, dom, off)

    hands_together = max(0.0, min(1.0, 1.0 - contact_dist * 3.5))
    prep_together = max(0.0, min(1.0, 1.0 - prep_dist * 3.0))

    # Map grip quality into contact_point_forward for shared diagnostician thresholds.
    grip_score = round((hands_together * 0.7 + prep_together * 0.3), 3)

    return base.model_copy(
        update={
            "contact_point_forward": round(grip_score - 0.55, 3),
            "unit_turn_score": round(max(base.unit_turn_score, grip_score * 0.85), 3),
        }
    )
