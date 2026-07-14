"""Offline status API tests."""

from __future__ import annotations

from app.offline import get_offline_status


def test_offline_status_shape(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    data = get_offline_status()
    assert "pose_model_ready" in data
    assert "offline_capable" in data
    assert "internet_required_for" in data
    assert isinstance(data["notes"], list)
