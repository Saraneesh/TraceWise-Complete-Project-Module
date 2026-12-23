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
    signal_breakdown: dict[str, float] = Field(default_factory=dict)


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
    mode: str = "deterministic"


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
    scoring_weights: dict[str, float] = Field(default_factory=dict)
    services: list[ServiceDependencyIn] = Field(default_factory=list)


class WorkspaceCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""


class WorkspaceSummaryOut(BaseModel):
    id: int
    name: str
    description: str

    model_config = {"from_attributes": True}


class UserRegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class UserLoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str

    model_config = {"from_attributes": True}


class AuthResponseOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class IncidentStatusIn(BaseModel):
    status: str = Field(pattern="^(analysed|investigating|resolved|ignored)$")


class WebhookConfigIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    target_url: str = Field(min_length=1, max_length=500)
    min_severity: str = Field(default="ERROR", pattern="^(WARN|ERROR|CRITICAL)$")


class WebhookConfigOut(BaseModel):
    id: int
    name: str
    target_url: str
    min_severity: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertDeliveryOut(BaseModel):
    id: int
    incident_id: int
    webhook_name: str
    status: str
    payload_json: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class CalibrationOut(BaseModel):
    feedback_samples: int
    weights: dict[str, float]


class CodeLineOut(BaseModel):
    line_number: int
    content: str
    is_target: bool


class CodeContextItemOut(BaseModel):
    event_id: int
    service: str
    file_ref: str
    resolved_path: str
    target_line: int
    snippet: list[CodeLineOut]
    recent_commits: list[str]


class ApiTokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ApiTokenOut(BaseModel):
    id: int
    name: str
    token_prefix: str
    is_active: bool
    created_at: datetime
    raw_token: str | None = None

    model_config = {"from_attributes": True}


class RetentionPurgeOut(BaseModel):
    deleted_events: int
    deleted_uploads: int
    retention_days: int


class FixSuggestionOut(BaseModel):
    title: str
    root_service: str
    exception_type: str
    file_ref: str | None
    likely_cause: str
    suggested_patch: str
    verification_steps: list[str]
    blast_radius_services: list[str]
    downstream_error_count: int


class ServiceStatOut(BaseModel):
    service: str
    incidents: int
    error_events: int


class TimelineBucketOut(BaseModel):
    bucket: str
    total: int
    errors: int


class RawLogUploadIn(BaseModel):
    workspace_id: int = 1
    filename: str = "pasted.log"
    content: str = Field(min_length=1)


class WorkspaceAnalyticsOut(BaseModel):
    total_incidents: int
    total_events: int
    resolved_incidents: int
    anomaly_incidents: int
    avg_top_score: float
    by_severity: dict[str, int]
    by_status: dict[str, int]
    top_failing_services: list[ServiceStatOut]
    error_timeline: list[TimelineBucketOut] = Field(default_factory=list)


class IncidentAskIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class IncidentAskOut(BaseModel):
    answer: str
    cited_event_ids: list[int]
    suggested_followups: list[str]
    mode: str = "grounded_assistant"


class WatchedProjectIn(BaseModel):
    project_path: str = ""
    log_file_path: str = ""
    is_active: bool = True


class WatchedProjectOut(BaseModel):
    workspace_id: int
    project_path: str
    log_file_path: str
    is_active: bool
    discovered_logs: list[str] = Field(default_factory=list)
    events_ingested: int = 0
    last_scan_at: datetime | None = None
    last_error: str = ""


class AiConfigIn(BaseModel):
    api_key: str = ""
    base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    model: str = "gemini-2.0-flash"


class AiConfigOut(BaseModel):
    configured: bool
    base_url: str
    model: str


class RunnableTargetOut(BaseModel):
    label: str
    kind: str
    command: str
    rel_path: str


class RunTargetIn(BaseModel):
    command: str = Field(min_length=1, max_length=300)


class RunTargetOut(BaseModel):
    command: str
    exit_code: int
    timed_out: bool
    output_preview: str
    incidents_created: int
    incident_ids: list[int]


class UnifiedDiffOut(BaseModel):
    file_path: str
    target_line: int
    diff_text: str
    can_apply: bool
    summary: str


class ApplyFixOut(BaseModel):
    applied: bool
    file_path: str
    backup_path: str
    diff_text: str
    message: str
