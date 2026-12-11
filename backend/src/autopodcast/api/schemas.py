"""Schémas Pydantic des contrats HTTP (couche API uniquement)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EndpointInfo(BaseModel):
    method: str
    path: str


class ApiInformation(BaseModel):
    name: str
    api_version: str
    endpoints: list[EndpointInfo]


class HealthStatus(BaseModel):
    status: str
    service: str
    version: str


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class ProfileOut(BaseModel):
    id: str
    name: str


class ProfileDetailOut(BaseModel):
    id: str
    name: str
    description: str
    expected_media: list[dict[str, str]]
    constraints: list[str]


class EpisodeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)
    profile_id: str = Field(max_length=100)


class EpisodeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)


class EpisodeOut(BaseModel):
    id: str
    title: str
    profile_id: str
    status: str
    created_at: datetime
    updated_at: datetime


class MontageSettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    silence_threshold_dbfs: float = Field(default=-40.0)
    song_entry_delay_s: float = Field(default=15.0)
    bed_lead_in_s: float = Field(default=5.0)
    bed_tail_out_s: float = Field(default=5.0)
    bed_attenuation_db: float = Field(default=-18.0)
    song_duck_attenuation_db: float = Field(default=-18.0)
    song_duck_min_attenuation_db: float = Field(default=-1.0)
    voice_background_margin_db: float = Field(default=18.0)
    duck_attack_s: float = Field(default=0.25)
    duck_release_s: float = Field(default=1.0)
    sample_rate: int = Field(default=48_000)
    output_format: str = Field(default="wav_16")
    target_duration_min_s: float = Field(default=5_100.0)
    target_duration_max_s: float = Field(default=5_700.0)
    target_duration_ideal_s: float = Field(default=5_400.0)


class MediaOut(BaseModel):
    id: str
    episode_id: str
    role: str
    original_filename: str
    format: str
    size_bytes: int
    created_at: datetime
    order_index: int | None = None


class MediaOrderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_index: int = Field(ge=1, le=1000)


class AnalysisItemOut(BaseModel):
    media_id: str
    role: str
    original_filename: str
    format: str
    size_bytes: int
    order_index: int | None = None
    sample_rate: int | None = None
    channels: int | None = None
    duration_ms: int | None = None
    peak_dbfs: float | None = None
    rms_dbfs: float | None = None
    audio_format: str | None = None
    error: str | None = None
    message: str | None = None


class AnalysisOut(BaseModel):
    episode_id: str
    analyzed_at: str | None = None
    all_readable: bool | None = None
    items: list[AnalysisItemOut]


class SegmentationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    silence_threshold_dbfs: float | None = None


class CheckOut(BaseModel):
    check_id: str
    label: str
    state: str
    detail: str


class SegmentOut(BaseModel):
    kind: str
    start_ms: int
    end_ms: int
    duration_ms: int
    label: str
    media_id: str | None = None
    source_start_ms: int
    source_end_ms: int
    gain_db: float
    duck_gain_db: float | None = None
    duck_intervals_ms: list[list[int]]
    duck_gain_intervals_db: list[list[float]] = Field(default_factory=list)
    protected: bool


class TimelineOut(BaseModel):
    profile_id: str
    segments: list[SegmentOut]
    checks: list[CheckOut]
    removed_markers_ms: list[list[int]]
    total_duration_ms: int
    has_blocking_conflicts: bool


class MontageStatusOut(BaseModel):
    episode_status: str
    has_timeline: bool
    has_render: bool
    render: dict[str, Any] | None = None


class TaskLogOut(BaseModel):
    timestamp: str
    level: str
    message: str


class TaskOut(BaseModel):
    id: str
    kind: str
    episode_id: str
    status: str
    progress: float
    message: str | None = None
    result: dict[str, Any] | None
    error: ErrorBody | None
    created_at: datetime
    updated_at: datetime
    logs: list[TaskLogOut] = []
