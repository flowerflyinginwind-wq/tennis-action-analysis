"""Offline readiness helpers."""

from __future__ import annotations

import os

from app.cv.pose import pose_model_ready


def get_offline_status() -> dict:
    model_ready = pose_model_ready()
    openai_configured = bool(os.getenv("OPENAI_API_KEY", "").strip())

    internet_required: list[str] = []
    if not model_ready:
        internet_required.append("pose_model_download")

    notes: list[str] = []
    if model_ready:
        notes.append("骨架模型已就绪，核心分析无需互联网。")
    else:
        notes.append("首次使用需联网运行 python scripts/download_models.py 下载模型。")
    if not openai_configured:
        notes.append("未配置 OpenAI，教练报告与追问使用本地规则（可完全离线）。")

    return {
        "pose_model_ready": model_ready,
        "openai_configured": openai_configured,
        "offline_capable": model_ready,
        "internet_required_for": internet_required,
        "notes": notes,
    }
