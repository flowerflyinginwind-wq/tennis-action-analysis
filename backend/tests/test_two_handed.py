"""Two-handed backhand tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agents.two_handed_diagnostician import diagnose_two_handed_backhand
from app.models.schemas import BiomechanicsMetrics, SkillLevel, StrokePhases


def test_two_handed_detects_wide_hands():
    metrics = BiomechanicsMetrics(
        hip_rotation_deg=35,
        shoulder_turn_deg=60,
        unit_turn_score=0.5,
        contact_point_forward=-0.2,
        contact_height_ratio=0.5,
        swing_path_type="flat",
        follow_through_height=0.7,
        weight_transfer_score=0.4,
        stance_width_ratio=1.0,
        wrist_speed_peak=0.12,
    )
    phases = StrokePhases(prep=5, backswing=20, contact=40, follow_through=55)
    issues = diagnose_two_handed_backhand(metrics, phases, SkillLevel.beginner)
    assert any(i.id == "hands_too_wide" for i in issues)
