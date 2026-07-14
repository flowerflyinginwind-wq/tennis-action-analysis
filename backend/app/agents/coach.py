"""Coach agent: generate human-readable coaching via LLM or fallback."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from app.models.schemas import (
    BackhandStyle,
    BiomechanicsMetrics,
    CoachingReport,
    CoachingTip,
    DrillRecommendation,
    Issue,
    ReliabilityReport,
    SkillLevel,
    StrokePhases,
    StrokeType,
)

DRILL_LIBRARY: dict[str, DrillRecommendation] = {
    "late_contact": DrillRecommendation(
        name="身前击球点练习",
        steps=[
            "在身前地面放一条毛巾作为目标点。",
            "慢速挥拍，让击球时球拍落在毛巾前方。",
            "逐渐提高挥拍速度，保持击球点在身前。",
            "连续完成 20 次，记录击球点是否稳定前移。",
        ],
    ),
    "insufficient_unit_turn": DrillRecommendation(
        name="肩髋分离转体练习",
        steps=[
            "侧身站立，非持拍手扶墙保持平衡。",
            "先转肩再转髋，感受肩髋分离。",
            "无球空挥 15 次，强调转体带动挥拍。",
            "加入慢速抛球，检查转体是否连贯。",
        ],
    ),
    "low_follow_through": DrillRecommendation(
        name="高随挥过肩练习",
        steps=[
            "对墙或对网慢速击球。",
            "每次挥拍后球拍必须停在对侧肩膀上方。",
            "若随挥过低，重新来过不计入次数。",
            "完成 15 次合格随挥。",
        ],
    ),
    "no_weight_transfer": DrillRecommendation(
        name="前脚重心转移练习",
        steps=[
            "准备时重心在后脚。",
            "挥拍过程中将重心转移到前脚。",
            "击球瞬间前脚承重明显增加。",
            "慢速重复 20 次，感受前后脚重心变化。",
        ],
    ),
    "narrow_stance": DrillRecommendation(
        name="宽站位准备练习",
        steps=[
            "双脚略宽于肩，膝盖微屈。",
            "保持该宽度完成准备与引拍。",
            "检查击球后是否仍能稳定落地。",
            "连续 10 次正手，站位宽度保持一致。",
        ],
    ),
    "arm_only_swing": DrillRecommendation(
        name="髋部主导发力练习",
        steps=[
            "非持拍手握球拍中部限制手臂单独发力。",
            "先转髋再带动手臂挥拍。",
            "慢速空挥 15 次，感受髋部启动。",
            "逐渐去掉辅助，保持相同发力顺序。",
        ],
    ),
}

ISSUE_TIPS: dict[str, str] = {
    "late_contact": "击球点偏后，尝试在身前更远处击球，避免等球靠近身体才出手。",
    "insufficient_unit_turn": "转体不充分，先转肩再转髋，用躯干带动挥拍而非只用手臂。",
    "low_follow_through": "随挥过低，挥拍后让球拍自然抬至对侧肩膀上方完成收拍。",
    "no_weight_transfer": "重心没有前移，击球时把重量从后脚转移到前脚。",
    "narrow_stance": "准备站位偏窄，双脚略宽于肩以保持稳定和发力空间。",
    "arm_only_swing": "手臂发力过多，先启动髋部旋转，再带动手臂完成挥拍。",
    "hands_too_wide": "双手握拍间距过大，击球时保持非持拍手辅助稳定，双手靠近握柄。",
}

SERVE_DRILL_LIBRARY: dict[str, DrillRecommendation] = {
    "low_toss": DrillRecommendation(
        name="稳定抛球高度练习",
        steps=[
            "非持拍手伸直，将球抛至头顶上方固定高度。",
            "不击球，仅练习 10 次连续抛球落点一致。",
            "加入慢速挥拍，检查抛球高度是否足够。",
            "逐渐加快节奏，保持抛球高度稳定。",
        ],
    ),
    "insufficient_knee_bend": DrillRecommendation(
        name="屈膝蹬地练习",
        steps=[
            "准备姿势膝盖微屈，重心略低。",
            "抛球同时双腿弯曲蓄力。",
            "蹬地向上发力击球，感受腿部驱动。",
            "慢速重复 15 次，关注屈膝深度。",
        ],
    ),
    "low_contact_point": DrillRecommendation(
        name="头顶击球点练习",
        steps=[
            "站在底线，想象头顶正上方有一条线。",
            "抛球后伸展手臂，在最高点击球。",
            "对墙练习，球拍触墙点尽量靠上。",
            "连续 15 次，检查击球点是否在头顶上方。",
        ],
    ),
    "short_follow_through": DrillRecommendation(
        name="完整发球随挥练习",
        steps=[
            "慢速发球，击球后球拍自然甩向持拍侧大腿外侧。",
            "身体重心进入场内。",
            "每次随挥不完整则重新来过。",
            "完成 12 次合格随挥。",
        ],
    ),
    "no_leg_drive": DrillRecommendation(
        name="腿部发力发球练习",
        steps=[
            "准备时重心在后脚，膝盖弯曲。",
            "抛球同时蹬地向上。",
            "击球瞬间身体向上伸展。",
            "慢速重复 15 次，感受腿部驱动。",
        ],
    ),
}

SERVE_ISSUE_TIPS: dict[str, str] = {
    "low_toss": "抛球偏低，尝试将球抛至头顶更高位置，留出充分挥拍空间。",
    "insufficient_knee_bend": "屈膝不足，准备时膝盖弯曲，用腿部蹬地带动向上发力。",
    "low_contact_point": "击球点偏低，在头顶最高处击球，充分伸展手臂。",
    "short_follow_through": "随挥不完整，击球后让球拍自然甩过身体完成收拍。",
    "no_leg_drive": "腿部发力不足，蹬地向上击球，不要只靠手臂甩动。",
}

TWO_HANDED_DRILL_LIBRARY: dict[str, DrillRecommendation] = {
    "hands_too_wide": DrillRecommendation(
        name="双手握拍紧凑练习",
        steps=[
            "非持拍手轻扶球拍颈或握柄中部，保持双手靠近。",
            "慢速反手挥拍，检查击球瞬间双手是否仍紧凑。",
            "若双手分离过大则重新来过。",
            "连续完成 15 次合格挥拍。",
        ],
    ),
    "insufficient_unit_turn": DRILL_LIBRARY["insufficient_unit_turn"],
    "low_follow_through": DRILL_LIBRARY["low_follow_through"],
    "no_weight_transfer": DRILL_LIBRARY["no_weight_transfer"],
}


def _fallback_report(
    issues: list[Issue],
    metrics: BiomechanicsMetrics,
    phases: StrokePhases,
    reliability_note: str | None = None,
    stroke_type: StrokeType = StrokeType.forehand,
    backhand_style: BackhandStyle = BackhandStyle.one_handed,
) -> CoachingReport:
    is_serve = stroke_type == StrokeType.serve
    is_backhand = stroke_type == StrokeType.backhand
    is_two_handed = is_backhand and backhand_style == BackhandStyle.two_handed
    tips_map = SERVE_ISSUE_TIPS if is_serve else ISSUE_TIPS
    if is_two_handed:
        drill_lib = TWO_HANDED_DRILL_LIBRARY
        default_drill_key = "hands_too_wide"
        stroke_label = "双手反手"
    elif is_serve:
        drill_lib = SERVE_DRILL_LIBRARY
        default_drill_key = "low_toss"
        stroke_label = "发球"
    elif is_backhand:
        drill_lib = DRILL_LIBRARY
        default_drill_key = "insufficient_unit_turn"
        stroke_label = "反手"
    else:
        drill_lib = DRILL_LIBRARY
        default_drill_key = "insufficient_unit_turn"
        stroke_label = "正手"

    score = max(40, 100 - len(issues) * 12)
    if reliability_note:
        score = min(score, 75)

    top_issues = issues[:3] if issues else []

    tips = [
        CoachingTip(issue_id=issue.id, tip=tips_map.get(issue.id, issue.evidence))
        for issue in top_issues
    ]
    if not tips:
        tips = [
            CoachingTip(
                issue_id="good_form",
                tip=f"整体{stroke_label}动作较稳定，可继续巩固击球点与转体节奏。"
                if is_backhand
                else (
                    f"整体{stroke_label}动作较稳定，可继续巩固抛球与发力节奏。"
                    if is_serve
                    else "整体动作较稳定，可继续练习保持击球点与转体节奏。"
                ),
            )
        ]

    primary = top_issues[0].id if top_issues else default_drill_key
    drill = drill_lib.get(primary, drill_lib[default_drill_key])

    summary = (
        f"{stroke_label}动作存在若干可改进点，建议优先关注排名最高的问题。"
        if issues
        else f"{stroke_label}动作基础良好，可继续巩固关键技术要点。"
    )
    if reliability_note:
        summary = f"{reliability_note} {summary}"

    return CoachingReport(
        score=score,
        summary=summary,
        top3_tips=tips,
        recommended_drill=drill,
        key_frames={
            "contact": phases.contact,
            "follow_through": phases.follow_through,
        },
        reliability_note=reliability_note,
    )


def _call_openai(payload: dict[str, Any]) -> dict[str, Any] | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    system = (
        "你是专业网球教练。根据提供的生物力学指标和问题列表，输出 JSON："
        '{"score":0-100,"summary":"...","top3_tips":[{"issue_id":"...","tip":"..."}],'
        '"recommended_drill":{"name":"...","steps":["..."]}}。'
        "不得编造未提供的指标数值；tip 必须对应 issues 中的 issue_id。"
    )
    user = json.dumps(payload, ensure_ascii=False)

    with httpx.Client(timeout=20.0) as client:
        resp = client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "response_format": {"type": "json_object"},
            },
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return json.loads(content)


def run_coach(
    issues: list[Issue],
    metrics: BiomechanicsMetrics,
    phases: StrokePhases,
    skill_level: SkillLevel,
    reliability: ReliabilityReport | None = None,
    stroke_type: StrokeType = StrokeType.forehand,
    backhand_style: BackhandStyle = BackhandStyle.one_handed,
) -> CoachingReport:
    reliability_note = None
    if reliability and reliability.score < 0.55:
        reliability_note = "（机位或视频类型导致部分指标可信度较低，分数仅供参考。）"

    payload = {
        "stroke_type": stroke_type.value,
        "skill_level": skill_level.value,
        "metrics": metrics.model_dump(),
        "issues": [i.model_dump() for i in issues],
        "phases": phases.model_dump(),
        "reliability": reliability.model_dump() if reliability else None,
    }

    try:
        llm_data = _call_openai(payload)
        if llm_data:
            tips = [CoachingTip(**t) for t in llm_data.get("top3_tips", [])]
            drill_data = llm_data.get("recommended_drill", {})
            drill = DrillRecommendation(
                name=drill_data.get("name", "推荐练习"),
                steps=drill_data.get("steps", ["按教练提示完成慢速练习"]),
            )
            return CoachingReport(
                score=min(int(llm_data.get("score", 70)), 75) if reliability_note else int(llm_data.get("score", 70)),
                summary=llm_data.get("summary", ""),
                top3_tips=tips,
                recommended_drill=drill,
                key_frames={
                    "contact": phases.contact,
                    "follow_through": phases.follow_through,
                },
                reliability_note=reliability_note,
            )
    except Exception:
        pass

    return _fallback_report(issues, metrics, phases, reliability_note, stroke_type, backhand_style)
