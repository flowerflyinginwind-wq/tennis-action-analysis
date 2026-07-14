"""Biomechanics agent: compute forehand metrics."""

from __future__ import annotations

from app.cv.angles import compute_metrics
from app.models.schemas import BiomechanicsMetrics, DominantHand, PoseSequence, StrokePhases


def run_biomechanics(
    sequence: PoseSequence,
    phases: StrokePhases,
    dominant_hand: DominantHand,
) -> BiomechanicsMetrics:
    return compute_metrics(sequence, phases, dominant_hand)
