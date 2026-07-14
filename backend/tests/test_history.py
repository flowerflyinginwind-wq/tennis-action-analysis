"""History and trends storage tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schemas import AnalysisResult, CoachingReport, CoachingTip, DrillRecommendation, JobStatus
from app import storage


@pytest.fixture(autouse=True)
def temp_db(monkeypatch, tmp_path):
    db_path = tmp_path / "history.db"
    monkeypatch.setattr(storage, "DB_PATH", db_path)
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    yield


def _result(job_id: str, score: int, hip: float) -> AnalysisResult:
    return AnalysisResult(
        job_id=job_id,
        status=JobStatus.completed,
        stroke="forehand",
        metrics={"hip_rotation_deg": hip, "contact_point_forward": 0.1},
        coaching=CoachingReport(
            score=score,
            summary="test",
            top3_tips=[CoachingTip(issue_id="good_form", tip="ok")],
            recommended_drill=DrillRecommendation(name="drill", steps=["step"]),
        ),
    )


def test_progress_trends_delta():
    storage.save_history(_result("j1", 60, 30))
    storage.save_history(_result("j2", 72, 38))

    trends = storage.get_progress_trends()
    assert trends.sessions == 2
    assert trends.score_delta == 12
    assert trends.hip_rotation_delta == 8


def test_progress_trends_filtered_by_stroke():
    forehand = _result("j1", 60, 30)
    backhand = _result("j2", 70, 35)
    backhand.stroke = "backhand"
    storage.save_history(forehand)
    storage.save_history(backhand)

    all_trends = storage.get_progress_trends()
    assert all_trends.sessions == 2

    backhand_trends = storage.get_progress_trends(stroke="backhand")
    assert backhand_trends.sessions == 1
    assert backhand_trends.stroke == "backhand"
    assert backhand_trends.points[0].score == 70


def test_delete_history_entry():
    storage.save_history(_result("j-del", 55, 28))
    assert storage.delete_history_entry("j-del") is True
    assert storage.get_history_detail("j-del") is None
    assert storage.delete_history_entry("missing") is False


def test_clear_all_history():
    storage.save_history(_result("j-a", 60, 30))
    storage.save_history(_result("j-b", 70, 35))
    deleted = storage.clear_all_history()
    assert deleted >= 2
    assert storage.list_history() == []


def test_history_detail_roundtrip():
    storage.save_history(_result("j3", 80, 45))
    detail = storage.get_history_detail("j3")
    assert detail is not None
    assert detail.job_id == "j3"
    assert detail.coaching.score == 80
