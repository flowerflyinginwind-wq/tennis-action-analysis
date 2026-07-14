"""Critic agent: validate coach output against detected issues."""

from __future__ import annotations

from app.models.schemas import CoachingReport, Issue


def validate_coaching(issues: list[Issue], coaching: CoachingReport) -> tuple[bool, list[str]]:
    errors: list[str] = []
    valid_ids = {issue.id for issue in issues}
    valid_ids.add("good_form")

    for tip in coaching.top3_tips:
        if tip.issue_id not in valid_ids:
            errors.append(f"tip 引用了未知 issue_id: {tip.issue_id}")
        if not tip.tip.strip():
            errors.append("存在空建议文本")

    if not (0 <= coaching.score <= 100):
        errors.append("score 超出 0-100 范围")

    if not coaching.summary.strip():
        errors.append("summary 为空")

    if not coaching.recommended_drill.steps:
        errors.append("推荐练习步骤为空")

    return len(errors) == 0, errors
