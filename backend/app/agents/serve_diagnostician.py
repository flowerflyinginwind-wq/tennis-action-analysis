"""Serve issue detection rules."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import BiomechanicsMetrics, Issue, IssueSeverity, SkillLevel, StrokePhases


def _load_benchmarks() -> dict:
    path = Path(__file__).resolve().parents[1] / "rules" / "serve_benchmarks.json"
    return json.loads(path.read_text(encoding="utf-8"))


def diagnose_serve(
    metrics: BiomechanicsMetrics,
    phases: StrokePhases,
    skill_level: SkillLevel,
) -> list[Issue]:
    bench = _load_benchmarks()[skill_level.value]
    issues: list[Issue] = []

    toss = metrics.contact_height_ratio
    knee = metrics.unit_turn_score
    overhead = metrics.shoulder_turn_deg / 90.0
    follow = metrics.follow_through_height
    weight = metrics.weight_transfer_score

    if toss < bench["toss_height_ratio"]["min"]:
        issues.append(
            Issue(
                id="low_toss",
                severity=IssueSeverity.high,
                evidence_frame=phases.prep,
                evidence=f"抛球偏低（{toss:.2f}，建议 ≥ {bench['toss_height_ratio']['min']}）。",
                metric_value=toss,
            )
        )

    if knee < bench["knee_bend_score"]["min"]:
        issues.append(
            Issue(
                id="insufficient_knee_bend",
                severity=IssueSeverity.medium,
                evidence_frame=phases.backswing,
                evidence=f"屈膝不足（{knee:.2f}，建议 ≥ {bench['knee_bend_score']['min']}）。",
                metric_value=knee,
            )
        )

    if overhead < bench["overhead_contact_score"]["min"]:
        issues.append(
            Issue(
                id="low_contact_point",
                severity=IssueSeverity.high,
                evidence_frame=phases.contact,
                evidence=f"击球点偏低，未在头顶上方发力（{overhead:.2f}）。",
                metric_value=overhead,
            )
        )

    if follow < bench["follow_through_height"]["min"]:
        issues.append(
            Issue(
                id="short_follow_through",
                severity=IssueSeverity.medium,
                evidence_frame=phases.follow_through,
                evidence=f"随挥不完整（{follow:.2f}）。",
                metric_value=follow,
            )
        )

    if weight < bench["weight_transfer_score"]["min"]:
        issues.append(
            Issue(
                id="no_leg_drive",
                severity=IssueSeverity.medium,
                evidence_frame=phases.contact,
                evidence=f"腿部蹬地发力不足（{weight:.2f}）。",
                metric_value=weight,
            )
        )

    severity_order = {IssueSeverity.high: 0, IssueSeverity.medium: 1, IssueSeverity.low: 2}
    issues.sort(key=lambda i: severity_order[i.severity])
    return issues
