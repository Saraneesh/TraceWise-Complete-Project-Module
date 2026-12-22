"""Pydantic schemas for TraceWise REST APIs."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    id: int
    workspace_id: int
    filename: str
    status: str
    total_lines: int
    parsed_count: int
    malformed_count: int
    redacted_count: int
    incidents_created: int = 0
    uploaded_at: datetime


class StructuredEventIn(BaseModel):
    workspace_id: int = 1
    timestamp: datetime | None = None
    service: str
    severity: str = "ERROR"
    message: str
    exception_type: str | None = None
    file_ref: str | None = None
    trace_id: str | None = None
    environment: str = "development"


class LogEventOut(BaseModel):
    id: int
    service_name: str
    timestamp: datetime | None
    severity: str
    message: str
    normalized_message: str
    exception_type: str | None
    file_ref: str | None
    trace_id: str | None
    raw_line: str
    line_number: int
    was_redacted: bool
    is_malformed: bool
    out_of_order: bool
    relationship_type: str | None = None

    model_config = {"from_attributes": True}


class RootCauseCandidateOut(BaseModel):
    id: int
    rank: int
    event_id: int
    service: str
    candidate_cause: str
    score: float
    evidence: list[str]


class IncidentSummaryOut(BaseModel):
    id: int
    workspace_id: int
    title: str
    status: str
    severity: str
    primary_service: str
    first_seen: datetime | None
    last_seen: datetime | None
    event_count: int
    has_anomaly: bool

    model_config = {"from_attributes": True}


class AnalysisReportOut(BaseModel):
    summary: str
    recommendations: list[str]
    cited_event_ids: list[int]


class IncidentDetailOut(IncidentSummaryOut):
    limitations: list[str]
    candidates: list[RootCauseCandidateOut]
    report: AnalysisReportOut | None = None


class RootCauseResponseOut(BaseModel):
    incident_id: int
    status: str
    candidates: list[RootCauseCandidateOut]
    limitations: list[str]


class FeedbackIn(BaseModel):
    candidate_id: int
    rating: int = Field(ge=1, le=5)
    confirmed_cause: bool = False
    comment: str = ""


class FeedbackOut(BaseModel):
    id: int
    incident_id: int
    candidate_id: int
    rating: int
    confirmed_cause: bool
    comment: str

    model_config = {"from_attributes": True}


class ServiceDependencyIn(BaseModel):
    service_name: str
    depends_on: list[str] = Field(default_factory=list)


class WorkspaceOut(BaseModel):
    id: int
    name: str
    description: str
    services: list[ServiceDependencyIn] = Field(default_factory=list)
