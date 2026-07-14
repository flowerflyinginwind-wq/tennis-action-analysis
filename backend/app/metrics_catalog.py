"""Metric labels and benchmark catalog for the UI."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import SkillLevel, StrokeType

RULES_DIR = Path(__file__).resolve().parent / "rules"

GROUND_STROKE_LABELS: dict[str, tuple[str, str]] = {
    "hip_rotation_deg": ("髋部旋转", "°"),
    "shoulder_turn_deg": ("肩部转动", "°"),
    "unit_turn_score": ("转体得分", ""),
    "contact_point_forward": ("击球点前移", ""),
    "contact_height_ratio": ("击球高度比", ""),
    "follow_through_height": ("随挥高度", ""),
    "weight_transfer_score": ("重心转移", ""),
    "stance_width_ratio": ("站位宽度", ""),
    "wrist_speed_peak": ("挥拍速度", ""),
}

SERVE_METRIC_SPECS: list[dict[str, str]] = [
    {
        "metric_key": "contact_height_ratio",
        "bench_key": "toss_height_ratio",
        "label": "抛球高度",
        "unit": "",
    },
    {
        "metric_key": "unit_turn_score",
        "bench_key": "knee_bend_score",
        "label": "屈膝程度",
        "unit": "",
    },
    {
        "metric_key": "shoulder_turn_deg",
        "bench_key": "overhead_contact_score",
        "label": "头顶击球",
        "unit": "",
        "scale": "divide_90",
    },
    {
        "metric_key": "follow_through_height",
        "bench_key": "follow_through_height",
        "label": "随挥高度",
        "unit": "",
    },
    {
        "metric_key": "weight_transfer_score",
        "bench_key": "weight_transfer_score",
        "label": "腿部发力",
        "unit": "",
    },
    {
        "metric_key": "wrist_speed_peak",
        "bench_key": "wrist_speed_peak",
        "label": "挥拍速度",
        "unit": "",
    },
]


def _load_json(name: str) -> dict:
    return json.loads((RULES_DIR / name).read_text(encoding="utf-8"))


def get_metric_catalog(
    stroke: str,
    skill_level: str = "beginner",
    backhand_style: str | None = None,
) -> dict:
    try:
        level = SkillLevel(skill_level).value
    except ValueError:
        level = SkillLevel.beginner.value

    items: list[dict] = []

    if stroke == StrokeType.serve.value:
        bench = _load_json("serve_benchmarks.json")[level]
        for spec in SERVE_METRIC_SPECS:
            thresholds = bench[spec["bench_key"]]
            items.append(
                {
                    "key": spec["metric_key"],
                    "label": spec["label"],
                    "unit": spec["unit"],
                    "min": thresholds["min"],
                    "ideal": thresholds["ideal"],
                    "scale": spec.get("scale"),
                }
            )
        return {"stroke": stroke, "skill_level": level, "metrics": items}

    if stroke == StrokeType.backhand.value and backhand_style == "two_handed":
        bench = _load_json("two_handed_backhand_benchmarks.json")[level]
        label_overrides = {"contact_point_forward": ("双手握拍", "")}
        for key, thresholds in bench.items():
            label, unit = label_overrides.get(key, GROUND_STROKE_LABELS.get(key, (key, "")))
            items.append(
                {
                    "key": key,
                    "label": label,
                    "unit": unit,
                    "min": thresholds["min"],
                    "ideal": thresholds["ideal"],
                    "scale": None,
                }
            )
        return {
            "stroke": stroke,
            "skill_level": level,
            "backhand_style": "two_handed",
            "metrics": items,
        }

    bench_file = (
        "backhand_benchmarks.json"
        if stroke == StrokeType.backhand.value
        else "forehand_benchmarks.json"
    )
    bench = _load_json(bench_file)[level]

    for key, thresholds in bench.items():
        label, unit = GROUND_STROKE_LABELS.get(key, (key, ""))
        items.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "min": thresholds["min"],
                "ideal": thresholds["ideal"],
                "scale": None,
            }
        )

    return {"stroke": stroke, "skill_level": level, "metrics": items}


def metric_display_value(raw_value: float | None, scale: str | None) -> float | None:
    if raw_value is None:
        return None
    if scale == "divide_90":
        return round(raw_value / 90.0, 3)
    return raw_value
