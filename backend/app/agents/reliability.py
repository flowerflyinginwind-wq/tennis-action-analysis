"""Assess whether biomechanics measurements are reliable for the camera setup."""

from __future__ import annotations

from typing import Literal

from app.models.schemas import BiomechanicsMetrics, PoseSequence, ReliabilityReport, StrokePhases, StrokeType

ROTATION_SENSITIVE_ISSUES = {
    "insufficient_unit_turn",
    "arm_only_swing",
    "narrow_stance",
    "no_weight_transfer",
}

SERVE_SENSITIVE_ISSUES = {
    "insufficient_knee_bend",
    "no_leg_drive",
    "low_contact_point",
}


def _shoulder_width_at_contact(sequence: PoseSequence, contact_idx: int) -> float:
    if contact_idx >= len(sequence.frames):
        return 0.0
    lm = sequence.frames[contact_idx].landmarks
    return abs(lm[12].x - lm[11].x)


def _body_height_at_contact(sequence: PoseSequence, contact_idx: int) -> float:
    if contact_idx >= len(sequence.frames):
        return 1.0
    lm = sequence.frames[contact_idx].landmarks
    ankle_y = (lm[27].y + lm[28].y) / 2
    return max(ankle_y - lm[0].y, 0.1)


def assess_reliability(
    metrics: BiomechanicsMetrics,
    sequence: PoseSequence,
    phases: StrokePhases,
    stroke_type: StrokeType = StrokeType.forehand,
) -> ReliabilityReport:
    warnings: list[str] = []
    score = 1.0
    camera_angle: Literal["side", "oblique", "front_back", "unknown"] = "unknown"

    shoulder_w = _shoulder_width_at_contact(sequence, phases.contact)
    body_h = _body_height_at_contact(sequence, phases.contact)
    aspect = shoulder_w / body_h

    if aspect < 0.12:
        camera_angle = "front_back"
        score -= 0.35
        warnings.append("球员肩宽在画面中过窄，疑似正前方或正后方机位，转体数据不可信。")
    elif aspect < 0.2:
        camera_angle = "oblique"
        score -= 0.15
        warnings.append("机位偏斜（约 45° 或更远），部分指标可能偏差，建议使用正侧方 90° 重拍。")
    else:
        camera_angle = "side"

    rotation_measurable = True
    is_serve = stroke_type == StrokeType.serve
    if is_serve:
        if metrics.shoulder_turn_deg < 20 and metrics.wrist_speed_peak > 0.02:
            rotation_measurable = False
            score -= 0.35
            warnings.append(
                "测得头顶击球点偏低，但挥拍速度正常——常见于非侧拍或远景视频，"
                "不代表真实技术问题。请用正侧方练习视频重新分析。"
            )
    elif metrics.hip_rotation_deg < 10 and metrics.shoulder_turn_deg < 15:
        rotation_measurable = False
        score -= 0.4
        warnings.append(
            "测得髋肩旋转极低，但挥拍速度正常——常见于比赛转播或非侧拍视频，"
            "不代表真实技术问题。请用正侧方练习视频重新分析。"
        )

    if metrics.hip_rotation_deg < 5:
        score -= 0.15

    if sequence.width > 1280 or (sequence.width > 0 and sequence.frames and len(sequence.frames) > 100):
        pass  # no penalty

    score = max(0.0, min(1.0, score))

    if score < 0.55 and not any("比赛转播" in w for w in warnings):
        warnings.append("本次分析可信度偏低，分数仅供参考，请优先参考拍摄指引重拍。")

    return ReliabilityReport(
        score=round(score, 2),
        camera_angle=camera_angle,
        rotation_measurable=rotation_measurable,
        warnings=warnings,
    )


def filter_issues_by_reliability(
    issues: list,
    reliability: ReliabilityReport,
    stroke_type: StrokeType = StrokeType.forehand,
) -> list:
    if reliability.score >= 0.55 and reliability.rotation_measurable:
        return issues

    sensitive = (
        SERVE_SENSITIVE_ISSUES
        if stroke_type == StrokeType.serve
        else ROTATION_SENSITIVE_ISSUES
    )
    filtered = [i for i in issues if i.id not in sensitive]
    if len(filtered) < len(issues):
        return filtered
    return issues
