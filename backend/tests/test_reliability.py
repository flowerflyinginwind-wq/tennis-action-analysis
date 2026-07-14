"""Reliability assessment tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agents.reliability import assess_reliability, filter_issues_by_reliability
from app.models.schemas import (
    BiomechanicsMetrics,
    Issue,
    IssueSeverity,
    Landmark,
    PoseFrame,
    PoseSequence,
    StrokePhases,
)


def _make_sequence(shoulder_width: float) -> PoseSequence:
    lm = [Landmark(x=0, y=0, z=0, visibility=0) for _ in range(33)]
    lm[11] = Landmark(x=0.5 - shoulder_width / 2, y=0.4, visibility=1)
    lm[12] = Landmark(x=0.5 + shoulder_width / 2, y=0.4, visibility=1)
    lm[27] = Landmark(x=0.45, y=0.9, visibility=1)
    lm[28] = Landmark(x=0.55, y=0.9, visibility=1)
    lm[0] = Landmark(x=0.5, y=0.2, visibility=1)
    frame = PoseFrame(frame_index=0, timestamp_ms=0, landmarks=lm)
    return PoseSequence(frames=[frame], fps=30, width=640, height=480)


def test_low_rotation_triggers_unreliable_warning():
    metrics = BiomechanicsMetrics(
        hip_rotation_deg=0.01,
        shoulder_turn_deg=5,
        unit_turn_score=0.04,
        contact_point_forward=0.08,
        contact_height_ratio=0.7,
        swing_path_type="flat",
        follow_through_height=0.8,
        weight_transfer_score=0.4,
        stance_width_ratio=0.7,
        wrist_speed_peak=0.15,
    )
    phases = StrokePhases(prep=0, backswing=0, contact=0, follow_through=0)
    seq = _make_sequence(0.25)
    report = assess_reliability(metrics, seq, phases)
    assert report.score < 0.55
    assert not report.rotation_measurable
    assert report.warnings


def test_filter_removes_rotation_issues_when_unreliable():
    issues = [
        Issue(id="insufficient_unit_turn", severity=IssueSeverity.high, evidence_frame=0, evidence="x"),
        Issue(id="late_contact", severity=IssueSeverity.high, evidence_frame=0, evidence="y", metric_value=-0.1),
    ]
    from app.models.schemas import ReliabilityReport

    rel = ReliabilityReport(score=0.4, rotation_measurable=False, warnings=["test"])
    filtered = filter_issues_by_reliability(issues, rel)
    ids = {i.id for i in filtered}
    assert "insufficient_unit_turn" not in ids
    assert "late_contact" in ids
