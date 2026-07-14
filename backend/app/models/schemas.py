"""Pydantic schemas for agent handoff."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class SkillLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"


class DominantHand(str, Enum):
    right = "right"
    left = "left"


class StrokeType(str, Enum):
    forehand = "forehand"
    backhand = "backhand"
    serve = "serve"


class BackhandStyle(str, Enum):
    one_handed = "one_handed"
    two_handed = "two_handed"


class Landmark(BaseModel):
    x: float
    y: float
    z: float = 0.0
    visibility: float = 1.0


class PoseFrame(BaseModel):
    frame_index: int
    timestamp_ms: int
    landmarks: list[Landmark]


class PoseSequence(BaseModel):
    frames: list[PoseFrame]
    fps: float
    width: int
    height: int
    frame_stride: int = 1
    source_start_frame: int = 0


class QualityCheck(BaseModel):
    passed: bool
    body_detected_ratio: float
    full_body_ratio: float
    messages: list[str] = Field(default_factory=list)


class StrokePhases(BaseModel):
    prep: int
    backswing: int
    contact: int
    follow_through: int


class StrokeClassification(BaseModel):
    stroke: Literal["forehand", "backhand", "serve", "unknown"]
    dominant_hand: DominantHand = DominantHand.right
    phases: Optional[StrokePhases] = None
    contact_frame: Optional[int] = None
    confidence: float = 0.0
    message: str = ""


class BiomechanicsMetrics(BaseModel):
    hip_rotation_deg: float
    shoulder_turn_deg: float
    unit_turn_score: float
    contact_point_forward: float
    contact_height_ratio: float
    swing_path_type: Literal["topspin", "flat", "slice", "unknown"]
    follow_through_height: float
    weight_transfer_score: float
    stance_width_ratio: float
    wrist_speed_peak: float


class IssueSeverity(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class Issue(BaseModel):
    id: str
    severity: IssueSeverity
    evidence_frame: int
    evidence: str
    metric_value: Optional[float] = None


class DrillRecommendation(BaseModel):
    name: str
    steps: list[str]


class CoachingTip(BaseModel):
    issue_id: str
    tip: str


class CoachingReport(BaseModel):
    score: int
    summary: str
    top3_tips: list[CoachingTip]
    recommended_drill: DrillRecommendation
    key_frames: dict[str, int] = Field(default_factory=dict)
    reliability_note: Optional[str] = None


class ReliabilityReport(BaseModel):
    score: float = Field(ge=0, le=1)
    camera_angle: str = "unknown"
    rotation_measurable: bool = True
    warnings: list[str] = Field(default_factory=list)


class KeyFrameImage(BaseModel):
    label: str
    frame_index: int
    image_base64: str


class UserProfile(BaseModel):
    dominant_hand: DominantHand = DominantHand.right
    skill_level: SkillLevel = SkillLevel.beginner
    stroke_type: StrokeType = StrokeType.forehand
    backhand_style: BackhandStyle = BackhandStyle.one_handed


class AnalysisRequest(BaseModel):
    profile: UserProfile = Field(default_factory=UserProfile)


class AnalysisResult(BaseModel):
    job_id: str
    status: JobStatus
    stage: Optional[str] = None
    stroke: str = "unknown"
    quality: Optional[QualityCheck] = None
    reliability: Optional[ReliabilityReport] = None
    warnings: list[str] = Field(default_factory=list)
    phases: Optional[dict[str, int]] = None
    metrics: Optional[dict[str, Any]] = None
    issues: list[Issue] = Field(default_factory=list)
    coaching: Optional[CoachingReport] = None
    key_frame_images: list[KeyFrameImage] = Field(default_factory=list)
    error: Optional[str] = None
    processing_time_sec: Optional[float] = None
    skill_level: Optional[str] = None
    dominant_hand: Optional[str] = None
    backhand_style: Optional[str] = None


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str


class JobCreateResponse(BaseModel):
    job_id: str
    status: JobStatus


class VideoSegment(BaseModel):
    index: int
    start_frame: int
    end_frame: int
    start_sec: float
    end_sec: float
    peak_sec: float
    suggested_stroke: str
    stroke_label: str
    confidence: float


class VideoScanResult(BaseModel):
    scan_id: str
    duration_sec: float
    segments: list[VideoSegment] = Field(default_factory=list)


class HistoryEntry(BaseModel):
    id: int
    job_id: str
    created_at: str
    stroke: str
    score: Optional[int]
    hip_rotation_deg: Optional[float]
    summary: Optional[str]


class TrendPoint(BaseModel):
    job_id: str
    created_at: str
    score: Optional[int]
    hip_rotation_deg: Optional[float]
    contact_point_forward: Optional[float]
    reliability_score: Optional[float]


class ProgressTrends(BaseModel):
    points: list[TrendPoint]
    score_delta: Optional[float] = None
    hip_rotation_delta: Optional[float] = None
    sessions: int = 0
    stroke: str = "all"
