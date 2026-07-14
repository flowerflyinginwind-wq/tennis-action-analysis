"""MediaPipe pose extraction and quality checks."""

from __future__ import annotations

import math
import threading
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from app.models.schemas import Landmark, PoseFrame, PoseSequence, QualityCheck

VISIBILITY_THRESHOLD = 0.5
MAX_FRAMES = 30
TARGET_WIDTH = 400
FRAME_STRIDE = 4
MAX_SOURCE_SECONDS = 8
SCAN_STRIDE = 8
SCAN_WIDTH = 280

_landmarker: vision.PoseLandmarker | None = None
_landmarker_lock = threading.Lock()
_next_timestamp_ms = 0

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)

NOSE = 0
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_HIP, RIGHT_HIP = 23, 24
LEFT_WRIST, RIGHT_WRIST = 15, 16
LEFT_ANKLE, RIGHT_ANKLE = 27, 28


def pose_model_path() -> Path:
    models_dir = Path(__file__).resolve().parents[2] / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    return models_dir / "pose_landmarker_lite.task"


def pose_model_ready() -> bool:
    return pose_model_path().exists()


def download_pose_model(force: bool = False) -> Path:
    model_file = pose_model_path()
    if force and model_file.exists():
        model_file.unlink()
    if not model_file.exists():
        urllib.request.urlretrieve(MODEL_URL, model_file)
    return model_file


def _model_path() -> Path:
    return download_pose_model()


def _create_landmarker() -> vision.PoseLandmarker:
    options = vision.PoseLandmarkerOptions(
        base_options=python.BaseOptions(model_asset_path=str(_model_path())),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_pose_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return vision.PoseLandmarker.create_from_options(options)


def _get_landmarker() -> vision.PoseLandmarker:
    global _landmarker
    if _landmarker is None:
        _landmarker = _create_landmarker()
    return _landmarker


def _reserve_timestamp_block(frame_count: int, step_ms: int) -> int:
    """Allocate strictly increasing timestamps for one video under the landmarker lock."""
    global _next_timestamp_ms
    start = _next_timestamp_ms + step_ms
    _next_timestamp_ms = start + max(frame_count, 1) * step_ms
    return start


def _resize_frame(frame: np.ndarray, target_width: int) -> np.ndarray:
    h, w = frame.shape[:2]
    if w <= target_width:
        return frame
    scale = target_width / w
    new_h = int(h * scale)
    return cv2.resize(frame, (target_width, new_h), interpolation=cv2.INTER_AREA)


def _find_motion_window(cap: cv2.VideoCapture, fps: float) -> tuple[int, int]:
    """Fast pre-scan to locate the swing segment and avoid processing the whole clip."""
    max_source = int(fps * MAX_SOURCE_SECONDS)
    scores: list[float] = []
    indices: list[int] = []

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    prev_gray: np.ndarray | None = None
    read_index = 0

    while read_index < max_source:
        if read_index % SCAN_STRIDE != 0:
            if not cap.grab():
                break
            read_index += 1
            continue

        ok, frame = cap.read()
        if not ok:
            break

        h, w = frame.shape[:2]
        scan_h = max(1, int(SCAN_WIDTH * h / w))
        small = cv2.resize(frame, (SCAN_WIDTH, scan_h), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

        if prev_gray is not None:
            diff = cv2.absdiff(gray, prev_gray)
            scores.append(float(diff.mean()))
            indices.append(read_index)

        prev_gray = gray
        read_index += 1

    if not scores:
        return 0, min(max_source, int(fps * 4))

    peak_frame = indices[int(np.argmax(scores))]
    start = max(0, peak_frame - int(fps * 1.0))
    end = min(read_index, peak_frame + int(fps * 1.5))
    if end <= start:
        end = min(max_source, start + int(fps * 3))
    return start, end


def _read_rgb_frames(
    cap: cv2.VideoCapture,
    window_start: int,
    window_end: int,
    max_frames: int = MAX_FRAMES,
) -> list[np.ndarray]:
    """Decode and resize frames before MediaPipe inference."""
    cap.set(cv2.CAP_PROP_POS_FRAMES, window_start)
    rgb_frames: list[np.ndarray] = []
    read_index = window_start

    # Align to stride boundary so we don't skip an entire short window.
    remainder = read_index % FRAME_STRIDE
    if remainder:
        for _ in range(FRAME_STRIDE - remainder):
            if read_index >= window_end or not cap.grab():
                break
            read_index += 1

    while len(rgb_frames) < max_frames and read_index < window_end:
        if read_index % FRAME_STRIDE != 0:
            if not cap.grab():
                break
            read_index += 1
            continue

        ok, frame = cap.read()
        if not ok or frame is None or frame.size == 0:
            break

        frame = _resize_frame(frame, TARGET_WIDTH)
        rgb_frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        read_index += 1

    return rgb_frames


def _read_rgb_frames_from_start(
    cap: cv2.VideoCapture,
    fps: float,
    max_seconds: float = 6.0,
    max_frames: int = MAX_FRAMES,
) -> list[np.ndarray]:
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    window_end = total_frames if total_frames > 0 else int(fps * max_seconds)
    if window_end <= 0:
        window_end = int(fps * max_seconds)
    return _read_rgb_frames(cap, 0, window_end, max_frames=max_frames)


def _run_pose_inference(
    landmarker: vision.PoseLandmarker,
    rgb_frames: list[np.ndarray],
    step_ms: int,
) -> list[PoseFrame]:
    if not rgb_frames:
        return []

    start_ts = _reserve_timestamp_block(len(rgb_frames), step_ms)
    frames: list[PoseFrame] = []

    for output_index, rgb in enumerate(rgb_frames):
        timestamp_ms = start_ts + output_index * step_ms
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = landmarker.detect_for_video(mp_image, timestamp_ms)

        if result.pose_landmarks:
            landmarks = [
                Landmark(x=lm.x, y=lm.y, z=lm.z, visibility=lm.visibility)
                for lm in result.pose_landmarks[0]
            ]
        else:
            landmarks = [Landmark(x=0, y=0, z=0, visibility=0) for _ in range(33)]

        frames.append(
            PoseFrame(
                frame_index=output_index,
                timestamp_ms=timestamp_ms,
                landmarks=landmarks,
            )
        )

    return frames


def extract_pose_sequence(
    video_path: str,
    frame_window: tuple[int, int] | None = None,
    max_frames: int | None = None,
) -> PoseSequence:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Unable to open video file")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if fps <= 0:
        fps = 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if frame_window is not None:
        window_start, window_end = frame_window
    else:
        window_start, window_end = _find_motion_window(cap, fps)

    frame_limit = max_frames if max_frames is not None else MAX_FRAMES
    rgb_frames = _read_rgb_frames(cap, window_start, window_end, max_frames=frame_limit)
    if not rgb_frames:
        rgb_frames = _read_rgb_frames_from_start(cap, fps, max_frames=frame_limit)
    cap.release()

    step_ms = max(1, int((1000 / fps) * FRAME_STRIDE))

    with _landmarker_lock:
        landmarker = _get_landmarker()
        pose_frames = _run_pose_inference(landmarker, rgb_frames, step_ms)

    if not pose_frames:
        raise ValueError(
            "Video contains no readable frames. "
            "请使用 MP4/MOV 格式，避免浏览器压缩生成的 WebM。"
        )

    effective_fps = fps / FRAME_STRIDE
    return PoseSequence(
        frames=pose_frames,
        fps=effective_fps,
        width=width,
        height=height,
        frame_stride=FRAME_STRIDE,
        source_start_frame=window_start,
    )


def _visible(landmark: Landmark) -> bool:
    return landmark.visibility >= VISIBILITY_THRESHOLD


def _has_full_body(frame: PoseFrame) -> bool:
    lm = frame.landmarks
    required = [NOSE, LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP, LEFT_ANKLE, RIGHT_ANKLE]
    return all(_visible(lm[i]) for i in required)


def check_video_quality(sequence: PoseSequence) -> QualityCheck:
    total = len(sequence.frames)
    body_frames = 0
    full_body_frames = 0
    messages: list[str] = []

    for frame in sequence.frames:
        visible_count = sum(1 for lm in frame.landmarks if _visible(lm))
        if visible_count >= 15:
            body_frames += 1
        if _has_full_body(frame):
            full_body_frames += 1

    body_ratio = body_frames / total
    full_body_ratio = full_body_frames / total

    if body_ratio < 0.4:
        messages.append("未稳定检测到人体，请确保球员全身在画面中。")
    if full_body_ratio < 0.3:
        messages.append("全身入镜比例偏低，请后退相机或调大画面。")
    if body_ratio < 0.25:
        messages.append("画面可能过暗、过抖或人物过小，请重新拍摄。")

    passed = body_ratio >= 0.4 and full_body_ratio >= 0.25
    return QualityCheck(
        passed=passed,
        body_detected_ratio=round(body_ratio, 3),
        full_body_ratio=round(full_body_ratio, 3),
        messages=messages,
    )


def wrist_position(frame: PoseFrame, dominant_hand: str) -> tuple[float, float]:
    idx = RIGHT_WRIST if dominant_hand == "right" else LEFT_WRIST
    lm = frame.landmarks[idx]
    return lm.x, lm.y


def wrist_speed_series(sequence: PoseSequence, dominant_hand: str) -> list[float]:
    speeds = [0.0]
    prev = wrist_position(sequence.frames[0], dominant_hand)
    for frame in sequence.frames[1:]:
        curr = wrist_position(frame, dominant_hand)
        speeds.append(math.hypot(curr[0] - prev[0], curr[1] - prev[1]))
        prev = curr
    return speeds


def estimate_height_ratio(frame: PoseFrame) -> float:
    lm = frame.landmarks
    if not all(_visible(lm[i]) for i in [NOSE, LEFT_ANKLE, RIGHT_ANKLE]):
        return 1.0
    ankle_y = (lm[LEFT_ANKLE].y + lm[RIGHT_ANKLE].y) / 2
    return max(ankle_y - lm[NOSE].y, 0.1)
