"""Diagnostician agent: rule-based issue detection."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import BiomechanicsMetrics, Issue, IssueSeverity, SkillLevel, StrokePhases, StrokeType


def _load_benchmarks(stroke_type: StrokeType = StrokeType.forehand) -> dict:
    filename = (
        "backhand_benchmarks.json"
        if stroke_type == StrokeType.backhand
        else "forehand_benchmarks.json"
    )
    path = Path(__file__).resolve().parents[1] / "rules" / filename
    return json.loads(path.read_text(encoding="utf-8"))


def diagnose(
    metrics: BiomechanicsMetrics,
    phases: StrokePhases,
    skill_level: SkillLevel,
    stroke_type: StrokeType = StrokeType.forehand,
) -> list[Issue]:
    bench = _load_benchmarks(stroke_type)[skill_level.value]
    issues: list[Issue] = []

    if metrics.contact_point_forward < bench["contact_point_forward"]["min"]:
        issues.append(
            Issue(
                id="late_contact",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence=(
                    f"击球点偏后（前移量 {metrics.contact_point_forward}，"
                    f"建议 ≥ {bench['contact_point_forward']['min']}）。"
                ),
                metric_value=metrics.contact_point_forward,
            )
        )

    if metrics.hip_rotation_deg < bench["hip_rotation_deg"]["min"]:
        issues.append(
            Issue(
                id="insufficient_unit_turn",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence=(
                    f"髋部旋转不足（{metrics.hip_rotation_deg}°，"
                    f"建议 ≥ {bench['hip_rotation_deg']['min']}°）。"
                ),
                metric_value=metrics.hip_rotation_deg,
            )
        )

    if metrics.follow_through_height < bench["follow_through_height"]["min"]:
        issues.append(
            Issue(
                id="low_follow_through",
                severity=IssueSeverity.medium,
                evidence_frame=phases.follow_through,
                evidence=(
                    f"随挥高度偏低（{metrics.follow_through_height}，"
                    f"建议 ≥ {bench['follow_through_height']['min']}）。"
                ),
                metric_value=metrics.follow_through_height,
            )
        )

    if metrics.weight_transfer_score < bench["weight_transfer_score"]["min"]:
        issues.append(
            Issue(
                id="no_weight_transfer",
                severity=IssueSeverity.medium,
                evidence_frame=phases.contact,
                evidence=(
                    f"重心前移不足（{metrics.weight_transfer_score}，"
                    f"建议 ≥ {bench['weight_transfer_score']['min']}）。"
                ),
                metric_value=metrics.weight_transfer_score,
            )
        )

    if metrics.stance_width_ratio < bench["stance_width_ratio"]["min"]:
        issues.append(
            Issue(
                id="narrow_stance",
                severity=IssueSeverity.low,
                evidence_frame=phases.prep,
                evidence=(
                    f"准备站位偏窄（{metrics.stance_width_ratio}，"
                    f"建议 ≥ {bench['stance_width_ratio']['min']}）。"
                ),
                metric_value=metrics.stance_width_ratio,
            )
        )

    if (
        metrics.hip_rotation_deg < bench["hip_rotation_deg"]["min"] * 0.85
        and metrics.wrist_speed_peak >= bench["wrist_speed_peak"]["min"]
    ):
        issues.append(
            Issue(
                id="arm_only_swing",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence="手腕速度尚可但髋部参与不足，存在仅用手臂发力倾向。",
                metric_value=metrics.hip_rotation_deg,
            )
        )

    severity_order = {IssueSeverity.high: 0, IssueSeverity.medium: 1, IssueSeverity.low: 2}
    issues.sort(key=lambda i: severity_order[i.severity])
    return issues
