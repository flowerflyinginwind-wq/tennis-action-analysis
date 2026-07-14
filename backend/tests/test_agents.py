"""Component tests without real human video."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agents.coach import run_coach
from app.agents.critic import validate_coaching
from app.agents.diagnostician import diagnose
from app.models.schemas import (
    BiomechanicsMetrics,
    IssueSeverity,
    SkillLevel,
    StrokePhases,
)


def test_serve_diagnostician_detects_low_toss():
    from app.agents.serve_diagnostician import diagnose_serve

    metrics = BiomechanicsMetrics(
        hip_rotation_deg=30,
        shoulder_turn_deg=40,
        unit_turn_score=0.5,
        contact_point_forward=-0.2,
        contact_height_ratio=0.35,
        swing_path_type="unknown",
        follow_through_height=0.7,
        weight_transfer_score=0.5,
        stance_width_ratio=1.0,
        wrist_speed_peak=0.12,
    )
    phases = StrokePhases(prep=10, backswing=30, contact=50, follow_through=70)
    issues = diagnose_serve(metrics, phases, SkillLevel.beginner)
    ids = {i.id for i in issues}
    assert "low_toss" in ids


def test_diagnostician_detects_late_contact():
    metrics = BiomechanicsMetrics(
        hip_rotation_deg=40,
        shoulder_turn_deg=70,
        unit_turn_score=0.6,
        contact_point_forward=-0.1,
        contact_height_ratio=0.55,
        swing_path_type="flat",
        follow_through_height=0.7,
        weight_transfer_score=0.4,
        stance_width_ratio=1.1,
        wrist_speed_peak=0.12,
    )
    phases = StrokePhases(prep=10, backswing=30, contact=50, follow_through=70)
    issues = diagnose(metrics, phases, SkillLevel.beginner)
    ids = {i.id for i in issues}
    assert "late_contact" in ids


def test_coach_fallback_and_critic():
    metrics = BiomechanicsMetrics(
        hip_rotation_deg=25,
        shoulder_turn_deg=50,
        unit_turn_score=0.4,
        contact_point_forward=-0.08,
        contact_height_ratio=0.5,
        swing_path_type="flat",
        follow_through_height=0.5,
        weight_transfer_score=0.2,
        stance_width_ratio=0.7,
        wrist_speed_peak=0.15,
    )
    phases = StrokePhases(prep=5, backswing=20, contact=40, follow_through=60)
    issues = diagnose(metrics, phases, SkillLevel.beginner)
    coaching = run_coach(issues, metrics, phases, SkillLevel.beginner)
    ok, errors = validate_coaching(issues, coaching)
    assert coaching.score > 0
    assert coaching.top3_tips
    assert ok, errors
