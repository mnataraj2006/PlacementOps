"""Typed Pydantic schemas for all 12 agent tools, plans, and run inspection APIs."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictToolInput(BaseModel):
    """Base class for tool inputs forbidding arbitrary extra arguments."""

    model_config = ConfigDict(extra="forbid")


# 1. extract_recruitment_details
class ExtractRecruitmentInput(StrictToolInput):
    document_id: int | None = None
    raw_text: str | None = None


class ExtractRecruitmentOutput(BaseModel):
    document_id: int
    company_name: str | None = None
    job_role: str | None = None
    clarification_required: bool
    clarification_questions: list[str] = Field(default_factory=list)


# 2. validate_recruitment_details
class ValidateRecruitmentInput(StrictToolInput):
    document_id: int


class ValidateRecruitmentOutput(BaseModel):
    is_valid: bool
    drive_id: int | None = None
    drive_code: str | None = None
    clarification_required: bool
    clarification_questions: list[str] = Field(default_factory=list)


# 3. search_student_database
class SearchStudentDatabaseInput(StrictToolInput):
    departments: list[str] = Field(default_factory=list)
    graduation_years: list[int] = Field(default_factory=list)


class SearchStudentDatabaseOutput(BaseModel):
    candidate_count: int
    candidate_student_ids: list[int] = Field(default_factory=list)


# 4. evaluate_student_eligibility
class EvaluateEligibilityInput(StrictToolInput):
    drive_id: int


class EvaluateEligibilityOutput(BaseModel):
    drive_id: int
    total_evaluated: int
    eligible_count: int
    ineligible_count: int
    eligible_student_ids: list[int] = Field(default_factory=list)


# 5. generate_notification_drafts
class GenerateNotificationDraftsInput(StrictToolInput):
    drive_id: int
    limit: int = Field(default=50, ge=1, le=200)


class GenerateNotificationDraftsOutput(BaseModel):
    drive_id: int
    drafts_created: int
    notification_ids: list[int] = Field(default_factory=list)


# 6. request_human_approval
class RequestHumanApprovalInput(StrictToolInput):
    drive_id: int
    action_type: str = "send_recruitment_emails"
    summary: str = Field(min_length=5, max_length=500)


class RequestHumanApprovalOutput(BaseModel):
    approval_request_id: int
    status: str


# 7. send_approved_email
class SendApprovedEmailInput(StrictToolInput):
    drive_id: int
    test_recipients: list[str] = Field(default_factory=list)


class SendApprovedEmailOutput(BaseModel):
    drive_id: int
    sent_count: int
    dry_run: bool
    recipients: list[str] = Field(default_factory=list)


# 8. update_google_sheet
class UpdateGoogleSheetInput(StrictToolInput):
    drive_id: int


class UpdateGoogleSheetOutput(BaseModel):
    drive_id: int
    sheet_row_id: str
    mode: str


# 9. create_calendar_event
class CreateCalendarEventInput(StrictToolInput):
    drive_id: int


class CreateCalendarEventOutput(BaseModel):
    drive_id: int
    calendar_event_id: str
    mode: str


# 10. schedule_deadline_reminder
class ScheduleDeadlineReminderInput(StrictToolInput):
    drive_id: int


class ScheduleDeadlineReminderOutput(BaseModel):
    drive_id: int
    scheduled_job_key: str
    next_run_at: str | None = None


# 11. verify_execution
class VerifyExecutionInput(StrictToolInput):
    drive_id: int


class VerifyExecutionOutput(BaseModel):
    verified: bool
    checks_passed: list[str] = Field(default_factory=list)
    checks_failed: list[str] = Field(default_factory=list)


# 12. generate_execution_report
class GenerateExecutionReportInput(StrictToolInput):
    drive_id: int


class GenerateExecutionReportOutput(BaseModel):
    run_uuid: str
    drive_id: int
    status: str
    eligible_students: int
    notifications_sent: int
    verified: bool
    summary: str


# --- Planner Schemas ---
class PlannedStep(BaseModel):
    """Single step in an LLM-generated or fallback execution plan."""

    step_number: int = Field(ge=1, le=30)
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    justification: str = Field(min_length=5, max_length=400)


class AgentPlan(BaseModel):
    """Ordered plan of tool invocations produced by the planner."""

    goal_summary: str
    steps: list[PlannedStep] = Field(min_length=1, max_length=25)


# --- API Schemas ---
class AgentRunCreate(BaseModel):
    """Request to start an autonomous recruitment workflow run."""

    goal: str = Field(min_length=5, max_length=500)
    document_id: int | None = None
    max_steps: int = Field(default=20, ge=1, le=40)
    test_recipients: list[str] = Field(default_factory=list)


class ApprovalActionRequest(BaseModel):
    """Placement officer decision on a pending approval request."""

    decision: Literal["approved", "rejected", "modifications_requested", "cancelled"]
    notes: str | None = Field(default=None, max_length=500)
    auto_resume: bool = True


class ClarificationSubmitRequest(BaseModel):
    """Clarification answers submitted to resume a paused run."""

    answers: dict[str, Any]
    auto_resume: bool = True


class AgentTaskOut(BaseModel):
    id: int
    step_number: int
    task_name: str
    status: str
    attempt_count: int
    max_attempts: int
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ToolExecutionLogOut(BaseModel):
    id: int
    run_id: int | None = None
    task_id: int | None = None
    tool_name: str
    status: str
    request_payload: dict[str, Any] | None = None
    response_payload: dict[str, Any] | None = None
    duration_ms: int | None = None
    justification: str | None = None
    retry_count: int = 0
    error_message: str | None = None
    created_at: datetime


class ApprovalRequestOut(BaseModel):
    id: int
    run_id: int
    drive_id: int
    action_type: str
    status: str
    payload_hash: str | None = None
    requirement_version: int = 1
    expires_at: datetime | None = None
    payload_preview: dict[str, Any] | None = None
    reviewer_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class AgentRunSummaryOut(BaseModel):
    id: int
    run_uuid: str
    drive_id: int | None = None
    status: str
    current_step: int
    total_steps: int
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class AgentRunDetailOut(AgentRunSummaryOut):
    input_payload: dict[str, Any] | None = None
    output_summary: dict[str, Any] | None = None
    tasks: list[AgentTaskOut] = Field(default_factory=list)
    tool_logs: list[ToolExecutionLogOut] = Field(default_factory=list)
    approvals: list[ApprovalRequestOut] = Field(default_factory=list)
