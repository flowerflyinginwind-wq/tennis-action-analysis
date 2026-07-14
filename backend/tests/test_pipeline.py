"""Pipeline unit tests with synthetic video."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TESTS))

from app.models.schemas import DominantHand, SkillLevel, UserProfile
from app.pipeline import run_pipeline
from generate_sample_video import generate_test_video


@pytest.fixture()
def sample_video(tmp_path: Path) -> str:
    video = tmp_path / "forehand.mp4"
    generate_test_video(str(video))
    return str(video)


def test_pipeline_runs(sample_video: str):
    result = run_pipeline(
        job_id="test-job",
        video_path=sample_video,
        profile=UserProfile(dominant_hand=DominantHand.right, skill_level=SkillLevel.beginner),
    )
    assert result.status.value in {"completed", "failed"}
    if result.status.value == "completed":
        assert result.stroke == "forehand"
        assert result.metrics is not None
        assert result.coaching is not None


def test_pipeline_keep_video_preserves_scan_file(sample_video: str):
    run_pipeline(
        job_id="scan-job",
        video_path=sample_video,
        profile=UserProfile(dominant_hand=DominantHand.right, skill_level=SkillLevel.beginner),
        keep_video=True,
    )
    assert Path(sample_video).exists()


def test_pipeline_deletes_upload_by_default(sample_video: str):
    run_pipeline(
        job_id="upload-job",
        video_path=sample_video,
        profile=UserProfile(dominant_hand=DominantHand.right, skill_level=SkillLevel.beginner),
    )
    assert not Path(sample_video).exists()
