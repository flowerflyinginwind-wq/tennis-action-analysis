"""Two-handed backhand issue detection."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import BiomechanicsMetrics, Issue, IssueSeverity, SkillLevel, StrokePhases


def _load_benchmarks() -> dict:
    path = Path(__file__).resolve().parents[1] / "rules" / "two_handed_backhand_benchmarks.json"
    return json.loads(path.read_text(encoding="utf-8"))


def diagnose_two_handed_backhand(
    metrics: BiomechanicsMetrics,
    phases: StrokePhases,
    skill_level: SkillLevel,
) -> list[Issue]:
    bench = _load_benchmarks()[skill_level.value]
    issues: list[Issue] = []

    grip = metrics.contact_point_forward + 0.55
    if metrics.contact_point_forward < bench["contact_point_forward"]["min"]:
        issues.append(
            Issue(
                id="hands_too_wide",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence=(
                    f"双手握拍间距偏大（握拍得分 {grip:.2f}，"
                    f"建议 ≥ {bench['contact_point_forward']['min'] + 0.55:.2f}）。"
                ),
                metric_value=grip,
            )
        )

    if metrics.hip_rotation_deg < bench["hip_rotation_deg"]["min"]:
        issues.append(
            Issue(
                id="insufficient_unit_turn",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence=(
                    f"肩髋转体不足（{metrics.hip_rotation_deg}°，"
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
                evidence=f"随挥偏低（{metrics.follow_through_height}）。",
                metric_value=metrics.follow_through_height,
            )
        )

    if metrics.weight_transfer_score < bench["weight_transfer_score"]["min"]:
        issues.append(
            Issue(
                id="no_weight_transfer",
                severity=IssueSeverity.medium,
                evidence_frame=phases.contact,
                evidence=f"重心转移不足（{metrics.weight_transfer_score}）。",
                metric_value=metrics.weight_transfer_score,
            )
        )

    severity_order = {IssueSeverity.high: 0, IssueSeverity.medium: 1, IssueSeverity.low: 2}
    issues.sort(key=lambda i: severity_order[i.severity])
    return issues
