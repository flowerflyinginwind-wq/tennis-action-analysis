"""Job store and SQLite history."""

from __future__ import annotations

import asyncio
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.models.schemas import (
    AnalysisResult,
    HistoryEntry,
    JobStatus,
    ProgressTrends,
    TrendPoint,
    UserProfile,
)
from app.pipeline import run_pipeline

BASE_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BASE_DIR / ".uploads"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "history.db"

_jobs: dict[str, AnalysisResult] = {}
_scans: dict[str, dict] = {}


def _ensure_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _init_db() -> None:
    _ensure_dirs()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                stroke TEXT,
                score INTEGER,
                hip_rotation_deg REAL,
                summary TEXT,
                payload TEXT
            )
            """
        )
        conn.commit()


def init_store() -> None:
    _init_db()


def create_job() -> str:
    job_id = str(uuid.uuid4())
    _jobs[job_id] = AnalysisResult(job_id=job_id, status=JobStatus.pending)
    return job_id


def save_scan(scan_id: str, video_path: str, segments: list, duration_sec: float) -> None:
    _scans[scan_id] = {
        "video_path": video_path,
        "segments": segments,
        "duration_sec": duration_sec,
    }


def get_scan(scan_id: str) -> Optional[dict]:
    return _scans.get(scan_id)


def get_scan_segment(scan_id: str, segment_index: int) -> Optional[tuple[str, tuple[int, int]]]:
    record = _scans.get(scan_id)
    if not record:
        return None
    segments = record.get("segments") or []
    if segment_index < 0 or segment_index >= len(segments):
        return None
    segment = segments[segment_index]
    start_frame = segment.start_frame if hasattr(segment, "start_frame") else segment["start_frame"]
    end_frame = segment.end_frame if hasattr(segment, "end_frame") else segment["end_frame"]
    video_path = record["video_path"]
    return video_path, (start_frame, end_frame)


def get_job(job_id: str) -> Optional[AnalysisResult]:
    return _jobs.get(job_id)


async def process_job(
    job_id: str,
    video_path: str,
    profile: UserProfile,
    frame_window: tuple[int, int] | None = None,
    keep_video: bool = False,
) -> None:
    def on_stage(stage: str) -> None:
        current = _jobs.get(job_id)
        _jobs[job_id] = AnalysisResult(
            job_id=job_id,
            status=JobStatus.processing,
            stage=stage,
            quality=current.quality if current else None,
        )

    _jobs[job_id] = AnalysisResult(job_id=job_id, status=JobStatus.processing, stage="queued")
    try:
        result = await asyncio.to_thread(
            run_pipeline, job_id, video_path, profile, on_stage, frame_window, keep_video
        )
        _jobs[job_id] = result
        if result.status == JobStatus.completed:
            save_history(result)
    except Exception as exc:
        _jobs[job_id] = AnalysisResult(
            job_id=job_id,
            status=JobStatus.failed,
            stage="failed",
            error=f"分析过程出错: {exc}",
        )


def save_history(result: AnalysisResult) -> None:
    _init_db()
    created_at = datetime.now(timezone.utc).isoformat()
    score = result.coaching.score if result.coaching else None
    summary = result.coaching.summary if result.coaching else None
    hip = None
    if result.metrics:
        hip = result.metrics.get("hip_rotation_deg")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO analysis_history
            (job_id, created_at, stroke, score, hip_rotation_deg, summary, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.job_id,
                created_at,
                result.stroke,
                score,
                hip,
                summary,
                result.model_dump_json(),
            ),
        )
        conn.commit()


def list_history(limit: int = 10) -> list[HistoryEntry]:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT id, job_id, created_at, stroke, score, hip_rotation_deg, summary
            FROM analysis_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        HistoryEntry(
            id=row[0],
            job_id=row[1],
            created_at=row[2],
            stroke=row[3] or "unknown",
            score=row[4],
            hip_rotation_deg=row[5],
            summary=row[6],
        )
        for row in rows
    ]


def get_history_detail(job_id: str) -> Optional[AnalysisResult]:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT payload FROM analysis_history WHERE job_id = ? ORDER BY id DESC LIMIT 1",
            (job_id,),
        ).fetchone()
    if not row or not row[0]:
        return None
    return AnalysisResult.model_validate_json(row[0])


def delete_history_entry(job_id: str) -> bool:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("DELETE FROM analysis_history WHERE job_id = ?", (job_id,))
        conn.commit()
        return cur.rowcount > 0


def clear_all_history() -> int:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("DELETE FROM analysis_history")
        conn.commit()
        return cur.rowcount


def get_progress_trends(limit: int = 10, stroke: str | None = None) -> ProgressTrends:
    _init_db()
    import json

    allowed = {"forehand", "backhand", "serve"}
    stroke_filter = stroke if stroke in allowed else None

    with sqlite3.connect(DB_PATH) as conn:
        if stroke_filter:
            rows = conn.execute(
                """
                SELECT job_id, created_at, score, hip_rotation_deg, payload
                FROM analysis_history
                WHERE stroke = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (stroke_filter, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT job_id, created_at, score, hip_rotation_deg, payload
                FROM analysis_history
                WHERE stroke IN ('forehand', 'backhand', 'serve')
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    rows = list(reversed(rows))

    points: list[TrendPoint] = []
    for row in rows:
        payload = json.loads(row[4]) if row[4] else {}
        metrics = payload.get("metrics") or {}
        reliability = payload.get("reliability") or {}
        points.append(
            TrendPoint(
                job_id=row[0],
                created_at=row[1],
                score=row[2],
                hip_rotation_deg=row[3],
                contact_point_forward=metrics.get("contact_point_forward"),
                reliability_score=reliability.get("score"),
            )
        )

    score_delta = None
    hip_delta = None
    if len(points) >= 2:
        prev, latest = points[-2], points[-1]
        if prev.score is not None and latest.score is not None:
            score_delta = round(latest.score - prev.score, 1)
        if prev.hip_rotation_deg is not None and latest.hip_rotation_deg is not None:
            hip_delta = round(latest.hip_rotation_deg - prev.hip_rotation_deg, 1)

    return ProgressTrends(
        points=points,
        score_delta=score_delta,
        hip_rotation_delta=hip_delta,
        sessions=len(points),
        stroke=stroke_filter or "all",
    )
