"""Metrics catalog tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.metrics_catalog import get_metric_catalog, metric_display_value


def test_forehand_catalog_has_core_metrics():
    catalog = get_metric_catalog("forehand", "beginner")
    keys = {m["key"] for m in catalog["metrics"]}
    assert "hip_rotation_deg" in keys
    assert "follow_through_height" in keys


def test_serve_catalog_maps_toss_height():
    catalog = get_metric_catalog("serve", "beginner")
    toss = next(m for m in catalog["metrics"] if m["label"] == "抛球高度")
    assert toss["key"] == "contact_height_ratio"
    assert metric_display_value(45, "divide_90") == 0.5
