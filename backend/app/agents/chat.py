"""Chat follow-up based on completed analysis."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from app.models.schemas import AnalysisResult

ISSUE_LABELS = {
    "late_contact": "击球点偏后",
    "insufficient_unit_turn": "转体不足",
    "low_follow_through": "随挥过低",
    "no_weight_transfer": "重心未前移",
    "narrow_stance": "站位偏窄",
    "arm_only_swing": "手臂发力过多",
}


def _build_context(result: AnalysisResult) -> str:
    parts = [
        f"击球类型: {result.stroke}",
        f"分析可信度: {result.reliability.score if result.reliability else '未知'}",
    ]
    if result.metrics:
        parts.append(f"指标: {json.dumps(result.metrics, ensure_ascii=False)}")
    if result.issues:
        issue_text = "; ".join(
            f"{ISSUE_LABELS.get(i.id, i.id)}: {i.evidence}" for i in result.issues
        )
        parts.append(f"发现问题: {issue_text}")
    if result.coaching:
        parts.append(f"教练总结: {result.coaching.summary}")
    if result.warnings:
        parts.append(f"注意事项: {'; '.join(result.warnings)}")
    return "\n".join(parts)


def _fallback_answer(result: AnalysisResult, question: str) -> str:
    q = question.lower()
    if any(k in question for k in ("转体", "旋转", "髋")):
        if result.reliability and not result.reliability.rotation_measurable:
            return (
                "本次视频的转体数据可信度较低，可能因机位非正侧方（如比赛转播）导致。"
                "建议按页面上「正侧方 90°」指引重拍，再对比髋旋转指标。"
            )
        hip = (result.metrics or {}).get("hip_rotation_deg")
        if hip is not None:
            return f"本次测得髋部旋转约 {hip}°。侧拍练习时建议通过肩髋分离练习提升转体幅度。"
    if any(k in question for k in ("击球点", "contact", "偏后")):
        cp = (result.metrics or {}).get("contact_point_forward")
        if cp is not None:
            return f"击球点相对身体前移量约为 {cp}。若偏后，可在身前地面放标记物练习在身前击球。"
    if result.coaching and result.coaching.top3_tips:
        tips = "；".join(t.tip for t in result.coaching.top3_tips[:2])
        return f"根据本次分析：{tips}。如需更准确建议，请用正侧方视频重拍。"
    return "请结合报告中的改进建议与推荐练习；若分数异常偏低，请先检查是否使用了正侧方 90° 机位。"


def _call_openai(context: str, question: str) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    system = (
        "你是网球教练助手。仅根据提供的分析结果回答问题，不要编造未给出的数据。"
        "若数据可信度低，提醒用户重拍。回答简洁，3-5 句。"
    )
    with httpx.Client(timeout=45.0) as client:
        resp = client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"分析结果:\n{context}\n\n用户问题: {question}"},
                ],
            },
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()


def answer_question(result: AnalysisResult, question: str) -> str:
    question = question.strip()
    if not question:
        return "请输入你想了解的问题，例如：「我转体为什么不足？」"

    context = _build_context(result)
    try:
        llm = _call_openai(context, question)
        if llm:
            return llm
    except Exception:
        pass
    return _fallback_answer(result, question)
