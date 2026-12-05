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


class EpisodeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)
    profile_id: str = Field(max_length=100)


class EpisodeOut(BaseModel):
    id: str
    title: str
    profile_id: str
    status: str
    created_at: datetime
    updated_at: datetime


class MediaOut(BaseModel):
    id: str
    episode_id: str
    role: str
    original_filename: str
    format: str
    size_bytes: int
    created_at: datetime


class SegmentationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    silence_threshold_dbfs: float | None = None


class TaskOut(BaseModel):
    id: str
    kind: str
    episode_id: str
    status: str
    progress: float
    result: dict[str, Any] | None
    error: ErrorBody | None
    created_at: datetime
    updated_at: datetime
