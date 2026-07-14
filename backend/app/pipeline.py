"""Serial analysis pipeline orchestration."""

from __future__ import annotations

import base64
import time
from collections.abc import Callable
from pathlib import Path
from typing import Optional

import cv2

from app.agents.biomechanics import run_biomechanics
from app.agents.classifier import classify_stroke
from app.agents.coach import run_coach
from app.agents.critic import validate_coaching
from app.agents.diagnostician import diagnose
from app.agents.perception import run_perception
from app.agents.reliability import assess_reliability, filter_issues_by_reliability
from app.agents.serve_diagnostician import diagnose_serve
from app.agents.two_handed_diagnostician import diagnose_two_handed_backhand
from app.cv.serve_metrics import compute_serve_metrics
from app.cv.two_handed_backhand import compute_two_handed_backhand_metrics
from app.errors import translate_error
from app.cv.overlay import draw_landmarks_on_frame
from app.models.schemas import (
    AnalysisResult,
    JobStatus,
    KeyFrameImage,
    PoseSequence,
    BackhandStyle,
    StrokeType,
    UserProfile,
)

StageCallback = Callable[[str], None]


def _extract_key_frames(
    video_path: str,
    frame_indices: dict[str, int],
    sequence: Optional[PoseSequence] = None,
) -> list[KeyFrameImage]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []

    stride = sequence.frame_stride if sequence else 1
    start = sequence.source_start_frame if sequence else 0
    images: list[KeyFrameImage] = []
    try:
        for label, seq_idx in frame_indices.items():
            video_idx = start + seq_idx * stride
            cap.set(cv2.CAP_PROP_POS_FRAMES, video_idx)
            ok, frame = cap.read()
            if not ok:
                continue

            if sequence and seq_idx < len(sequence.frames):
                frame = draw_landmarks_on_frame(frame, sequence.frames[seq_idx].landmarks)

            h, w = frame.shape[:2]
            thumb_w = 360
            thumb_h = max(1, int(h * thumb_w / max(w, 1)))
            frame = cv2.resize(frame, (thumb_w, thumb_h))
            _, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 55])
            b64 = base64.b64encode(buffer).decode("ascii")
            images.append(KeyFrameImage(label=label, frame_index=video_idx, image_base64=b64))
    finally:
        cap.release()

    return images


def run_pipeline(
    job_id: str,
    video_path: str,
    profile: UserProfile,
    on_stage: Optional[StageCallback] = None,
    frame_window: tuple[int, int] | None = None,
    keep_video: bool = False,
) -> AnalysisResult:
    started = time.time()

    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    try:
        stage("perception")
        sequence, quality = run_perception(video_path, frame_window=frame_window)
        if not quality.passed:
            return AnalysisResult(
                job_id=job_id,
                status=JobStatus.failed,
                stage="failed",
                quality=quality,
                error="; ".join(quality.messages) or "视频质量不符合分析要求",
                processing_time_sec=round(time.time() - started, 2),
            )

        stage("classifier")
        classification = classify_stroke(
            sequence,
            profile.dominant_hand,
            profile.stroke_type,
            profile.backhand_style,
        )
        expected = profile.stroke_type.value
        if classification.stroke != expected or not classification.phases:
            return AnalysisResult(
                job_id=job_id,
                status=JobStatus.failed,
                stage="failed",
                stroke=classification.stroke,
                quality=quality,
                error=classification.message,
                processing_time_sec=round(time.time() - started, 2),
            )

        phases = classification.phases
        is_serve = profile.stroke_type == StrokeType.serve
        is_two_handed = (
            profile.stroke_type == StrokeType.backhand
            and profile.backhand_style == BackhandStyle.two_handed
        )

        stage("biomechanics")
        if is_serve:
            metrics = compute_serve_metrics(sequence, phases, profile.dominant_hand)
        elif is_two_handed:
            metrics = compute_two_handed_backhand_metrics(
                sequence, phases, profile.dominant_hand
            )
        else:
            metrics = run_biomechanics(sequence, phases, profile.dominant_hand)

        stage("reliability")
        reliability = assess_reliability(
            metrics, sequence, phases, stroke_type=profile.stroke_type
        )

        stage("diagnostician")
        if is_serve:
            issues = diagnose_serve(metrics, phases, profile.skill_level)
        elif is_two_handed:
            issues = diagnose_two_handed_backhand(metrics, phases, profile.skill_level)
        else:
            issues = diagnose(
                metrics, phases, profile.skill_level, stroke_type=profile.stroke_type
            )
        issues = filter_issues_by_reliability(
            issues, reliability, stroke_type=profile.stroke_type
        )

        stage("coach")
        coaching = run_coach(
            issues,
            metrics,
            phases,
            profile.skill_level,
            reliability=reliability,
            stroke_type=profile.stroke_type,
            backhand_style=profile.backhand_style,
        )
        ok, _ = validate_coaching(issues, coaching)
        if not ok:
            coaching = run_coach(
                issues,
                metrics,
                phases,
                profile.skill_level,
                reliability=reliability,
                stroke_type=profile.stroke_type,
                backhand_style=profile.backhand_style,
            )

        stage("keyframes")
        key_frames = _extract_key_frames(
            video_path,
            {
                "prep": phases.prep,
                "contact": phases.contact,
                "follow_through": phases.follow_through,
            },
            sequence=sequence,
        )

        stage("done")
        return AnalysisResult(
            job_id=job_id,
            status=JobStatus.completed,
            stage="done",
            stroke=classification.stroke,
            quality=quality,
            reliability=reliability,
            warnings=reliability.warnings,
            phases=phases.model_dump(),
            metrics=metrics.model_dump(),
            issues=issues,
            coaching=coaching,
            key_frame_images=key_frames,
            processing_time_sec=round(time.time() - started, 2),
            skill_level=profile.skill_level.value,
            dominant_hand=profile.dominant_hand.value,
            backhand_style=profile.backhand_style.value,
        )
    except Exception as exc:
        return AnalysisResult(
            job_id=job_id,
            status=JobStatus.failed,
            stage="failed",
            error=translate_error(str(exc)),
            processing_time_sec=round(time.time() - started, 2),
        )
    finally:
        if not keep_video:
            try:
                Path(video_path).unlink(missing_ok=True)
            except OSError:
                pass
