"""Schémas Pydantic des contrats HTTP (couche API uniquement)."""

from pydantic import BaseModel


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
