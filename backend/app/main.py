"""FastAPI application entrypoint."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.chat import answer_question
from app.models.schemas import (
    AnalysisResult,
    ChatResponse,
    DominantHand,
    HistoryEntry,
    JobCreateResponse,
    JobStatus,
    ProgressTrends,
    BackhandStyle,
    SkillLevel,
    StrokeType,
    UserProfile,
    VideoScanResult,
)
from app.metrics_catalog import get_metric_catalog
from app.agents.segmenter import scan_video_segments
from app.offline import get_offline_status
from app.storage import (
    UPLOAD_DIR,
    clear_all_history,
    create_job,
    delete_history_entry,
    get_history_detail,
    get_job,
    get_progress_trends,
    get_scan_segment,
    init_store,
    list_history,
    process_job,
    save_scan,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = ROOT_DIR / "frontend"

app = FastAPI(title="Tennis Coach API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_store()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/offline/status")
def offline_status() -> dict:
    return get_offline_status()


@app.post("/api/video/scan", response_model=VideoScanResult)
async def scan_video(
    video: UploadFile = File(...),
    dominant_hand: str = Form("right"),
) -> VideoScanResult:
    if not video.filename:
        raise HTTPException(status_code=400, detail="未提供视频文件")

    suffix = Path(video.filename).suffix.lower() or ".mp4"
    if suffix not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
        raise HTTPException(status_code=400, detail="不支持的视频格式")

    scan_id = str(uuid.uuid4())
    video_path = UPLOAD_DIR / f"scan_{scan_id}{suffix}"

    content = await video.read()
    if not content:
        raise HTTPException(status_code=400, detail="视频文件为空")
    video_path.write_bytes(content)

    try:
        hand = DominantHand(dominant_hand)
    except ValueError:
        hand = DominantHand.right

    try:
        duration_sec, segments = scan_video_segments(str(video_path), hand)
    except ValueError as exc:
        video_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    save_scan(scan_id, str(video_path), segments, duration_sec)
    return VideoScanResult(scan_id=scan_id, duration_sec=duration_sec, segments=segments)


@app.post("/api/analyze", response_model=JobCreateResponse)
async def analyze_video(
    background_tasks: BackgroundTasks,
    video: UploadFile | None = File(None),
    dominant_hand: str = Form("right"),
    skill_level: str = Form("beginner"),
    stroke_type: str = Form("forehand"),
    backhand_style: str = Form("one_handed"),
    scan_id: str | None = Form(None),
    segment_index: int | None = Form(None),
) -> JobCreateResponse:
    frame_window: tuple[int, int] | None = None
    video_path: Path

    if scan_id:
        if segment_index is None:
            raise HTTPException(status_code=400, detail="请选择要分析的动作片段")
        segment_info = get_scan_segment(scan_id, segment_index)
        if not segment_info:
            raise HTTPException(status_code=404, detail="扫描结果不存在或片段无效")
        video_path_str, frame_window = segment_info
        video_path = Path(video_path_str)
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="扫描视频已过期，请重新检测动作")
        job_id = create_job()
    else:
        if not video or not video.filename:
            raise HTTPException(status_code=400, detail="未提供视频文件")

        suffix = Path(video.filename).suffix.lower() or ".mp4"
        if suffix not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
            raise HTTPException(status_code=400, detail="不支持的视频格式")

        job_id = create_job()
        video_path = UPLOAD_DIR / f"{job_id}{suffix}"

        content = await video.read()
        if not content:
            raise HTTPException(status_code=400, detail="视频文件为空")
        video_path.write_bytes(content)

    try:
        hand = DominantHand(dominant_hand)
    except ValueError:
        hand = DominantHand.right

    try:
        level = SkillLevel(skill_level)
    except ValueError:
        level = SkillLevel.beginner

    try:
        stroke = StrokeType(stroke_type)
    except ValueError:
        stroke = StrokeType.forehand

    try:
        bh_style = BackhandStyle(backhand_style)
    except ValueError:
        bh_style = BackhandStyle.one_handed

    profile = UserProfile(
        dominant_hand=hand,
        skill_level=level,
        stroke_type=stroke,
        backhand_style=bh_style,
    )
    background_tasks.add_task(
        process_job, job_id, str(video_path), profile, frame_window, bool(scan_id)
    )

    return JobCreateResponse(job_id=job_id, status=JobStatus.pending)


@app.get("/api/analyze/{job_id}", response_model=AnalysisResult)
def get_analysis(job_id: str) -> AnalysisResult:
    result = get_job(job_id)
    if not result:
        raise HTTPException(status_code=404, detail="任务不存在")
    return result


@app.get("/api/history", response_model=list[HistoryEntry])
def history(limit: int = 10):
    return list_history(limit=limit)


@app.delete("/api/history")
def clear_history() -> dict[str, int]:
    deleted = clear_all_history()
    return {"deleted": deleted}


@app.get("/api/history/trends", response_model=ProgressTrends)
def history_trends(limit: int = 10, stroke: str | None = None) -> ProgressTrends:
    return get_progress_trends(limit=limit, stroke=stroke)


@app.get("/api/history/{job_id}", response_model=AnalysisResult)
def history_detail(job_id: str) -> AnalysisResult:
    result = get_history_detail(job_id)
    if not result:
        raise HTTPException(status_code=404, detail="历史记录不存在")
    return result


@app.get("/api/metrics/catalog")
def metric_catalog(
    stroke: str = "forehand",
    skill_level: str = "beginner",
    backhand_style: str | None = None,
) -> dict:
    allowed = {s.value for s in StrokeType}
    if stroke not in allowed:
        raise HTTPException(status_code=400, detail="无效的击球类型")
    return get_metric_catalog(stroke, skill_level, backhand_style)


@app.delete("/api/history/{job_id}")
def delete_history(job_id: str) -> dict[str, bool]:
    if not delete_history_entry(job_id):
        raise HTTPException(status_code=404, detail="历史记录不存在")
    return {"ok": True}


@app.post("/api/analyze/{job_id}/ask", response_model=ChatResponse)
def ask_about_analysis(job_id: str, question: str = Form(...)) -> ChatResponse:
    result = get_job(job_id)
    if not result:
        raise HTTPException(status_code=404, detail="任务不存在")
    if result.status != JobStatus.completed:
        raise HTTPException(status_code=400, detail="请等待分析完成后再提问")
    return ChatResponse(answer=answer_question(result, question))


@app.get("/")
def index():
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Tennis Coach API"}


@app.get("/manifest.json", include_in_schema=False)
def manifest():
    path = FRONTEND_DIR / "manifest.json"
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/manifest-iphone.json", include_in_schema=False)
def manifest_iphone():
    path = FRONTEND_DIR / "manifest-iphone.json"
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    path = FRONTEND_DIR / "sw.js"
    return FileResponse(path, media_type="application/javascript")


@app.get("/sw-iphone.js", include_in_schema=False)
def service_worker_iphone():
    path = FRONTEND_DIR / "sw-iphone.js"
    return FileResponse(path, media_type="application/javascript")


@app.get("/iphone", include_in_schema=False)
def iphone_app():
    path = FRONTEND_DIR / "iphone.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="iPhone 版未找到")
    return FileResponse(path)


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
