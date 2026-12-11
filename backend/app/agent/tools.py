"""Deterministic implementations of the 12 approved PlacementOps agent tools."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
import uuid

from sqlalchemy import select

from app.agent.registry import RecoverableToolError, ToolContext, ToolDefinition, ToolRegistry
from app.agent.schemas import (
    CreateCalendarEventInput,
    CreateCalendarEventOutput,
    EvaluateEligibilityInput,
    EvaluateEligibilityOutput,
    ExtractRecruitmentInput,
    ExtractRecruitmentOutput,
    GenerateExecutionReportInput,
    GenerateExecutionReportOutput,
    GenerateNotificationDraftsInput,
    GenerateNotificationDraftsOutput,
    RequestHumanApprovalInput,
    RequestHumanApprovalOutput,
    ScheduleDeadlineReminderInput,
    ScheduleDeadlineReminderOutput,
    SearchStudentDatabaseInput,
    SearchStudentDatabaseOutput,
    SendApprovedEmailInput,
    SendApprovedEmailOutput,
    UpdateGoogleSheetInput,
    UpdateGoogleSheetOutput,
    ValidateRecruitmentInput,
    ValidateRecruitmentOutput,
    VerifyExecutionInput,
    VerifyExecutionOutput,
)
from app.models.agent import (
    AgentMemory,
    AgentRun,
    ApprovalRequest,
    Notification,
    ScheduledJob,
)
from app.models.ingestion import IngestedDocument
from app.models.recruitment import Company, EligibilityResult, RecruitmentDrive
from app.models.student import Student
from app.services.eligibility.service import EligibilityService
from app.services.integrations.base import IntegrationError
from app.services.integrations.calendar_adapter import CalendarAdapter
from app.services.integrations.gmail_adapter import GmailAdapter
from app.services.integrations.sheets_adapter import SheetsAdapter


async def tool_extract_recruitment_details(
    ctx: ToolContext, args: ExtractRecruitmentInput
) -> ExtractRecruitmentOutput:
    """Load extracted recruitment details from an ingested document."""
    if args.document_id is None:
        raise ValueError("document_id is required for extract_recruitment_details.")

    doc = ctx.db.scalar(
        select(IngestedDocument).where(IngestedDocument.id == args.document_id)
    )
    if doc is None:
        raise ValueError(f"IngestedDocument {args.document_id} not found.")

    extracted = doc.extracted_data or {}
    return ExtractRecruitmentOutput(
        document_id=doc.id,
        company_name=extracted.get("company_name"),
        job_role=extracted.get("job_role"),
        clarification_required=doc.clarification_required,
        clarification_questions=doc.clarification_questions or [],
    )


async def tool_validate_recruitment_details(
    ctx: ToolContext, args: ValidateRecruitmentInput
) -> ValidateRecruitmentOutput:
    """Validate extracted recruitment data and persist Company + RecruitmentDrive."""
    doc = ctx.db.scalar(
        select(IngestedDocument).where(IngestedDocument.id == args.document_id)
    )
    if doc is None:
        raise ValueError(f"IngestedDocument {args.document_id} not found.")

    if doc.clarification_required:
        return ValidateRecruitmentOutput(
            is_valid=False,
            clarification_required=True,
            clarification_questions=doc.clarification_questions or [],
        )

    data = doc.extracted_data or {}
    company_name = (data.get("company_name") or "").strip()
    job_role = (data.get("job_role") or "").strip()
    if not company_name or not job_role:
        return ValidateRecruitmentOutput(
            is_valid=False,
            clarification_required=True,
            clarification_questions=["Company name and job role are required."],
        )

    company = ctx.db.scalar(select(Company).where(Company.name == company_name))
    if company is None:
        company = Company(name=company_name, hr_contact_email=doc.source_sender)
        ctx.db.add(company)
        ctx.db.flush()

    drive_code = f"DRV-{doc.id}-{doc.content_hash[:8].upper()}"
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.drive_code == drive_code)
    )

    deadline_dt = None
    if data.get("registration_deadline"):
        try:
            deadline_dt = datetime.fromisoformat(
                str(data["registration_deadline"]).replace("Z", "+00:00")
            )
        except ValueError:
            deadline_dt = None

    if drive is None:
        drive = RecruitmentDrive(
            company_id=company.id,
            drive_code=drive_code,
            title=f"{company_name} - {job_role}",
            job_role=job_role,
            min_cgpa=Decimal(str(data.get("min_cgpa") or "0.00")),
            min_class_10_percentage=(
                Decimal(str(data["min_class_10_percentage"]))
                if data.get("min_class_10_percentage") is not None
                else None
            ),
            min_class_12_percentage=(
                Decimal(str(data["min_class_12_percentage"]))
                if data.get("min_class_12_percentage") is not None
                else None
            ),
            max_backlogs=int(data.get("allowed_active_backlogs") or 0),
            allowed_departments=data.get("eligible_departments") or [],
            eligible_graduation_years=data.get("graduation_batch") or [],
            required_skills=data.get("required_skills") or [],
            registration_deadline=deadline_dt,
            status="active",
            source_document_text=doc.raw_text,
            extracted_payload=data,
        )
        ctx.db.add(drive)
        ctx.db.flush()

    run = ctx.db.scalar(select(AgentRun).where(AgentRun.id == ctx.run_id))
    if run is not None:
        run.drive_id = drive.id

    return ValidateRecruitmentOutput(
        is_valid=True,
        drive_id=drive.id,
        drive_code=drive.drive_code,
        clarification_required=False,
        clarification_questions=[],
    )


async def tool_search_student_database(
    ctx: ToolContext, args: SearchStudentDatabaseInput
) -> SearchStudentDatabaseOutput:
    """Query synthetic students matching department and graduation year scope."""
    stmt = select(Student)
    if args.departments:
        depts = [d.strip().upper() for d in args.departments if d.strip()]
        if depts:
            stmt = stmt.where(Student.department.in_(depts))
    if args.graduation_years:
        stmt = stmt.where(Student.graduation_year.in_(args.graduation_years))

    students = list(ctx.db.scalars(stmt.order_by(Student.id.asc())).all())
    return SearchStudentDatabaseOutput(
        candidate_count=len(students),
        candidate_student_ids=[s.id for s in students],
    )


async def tool_evaluate_student_eligibility(
    ctx: ToolContext, args: EvaluateEligibilityInput
) -> EvaluateEligibilityOutput:
    """Apply deterministic eligibility rules via EligibilityService."""
    summary = EligibilityService(ctx.db).evaluate_drive(
        args.drive_id,
        run_id=ctx.run_id,
        persist=True,
    )
    eligible_ids = [item.student_id for item in summary.items if item.decision == "ELIGIBLE"]
    return EvaluateEligibilityOutput(
        drive_id=args.drive_id,
        total_evaluated=summary.total_evaluated,
        eligible_count=summary.eligible_count,
        ineligible_count=summary.not_eligible_count + summary.needs_review_count,
        eligible_student_ids=eligible_ids,
    )


async def tool_generate_notification_drafts(
    ctx: ToolContext, args: GenerateNotificationDraftsInput
) -> GenerateNotificationDraftsOutput:
    """Create draft personalized notifications for eligible students."""
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is None:
        raise ValueError(f"RecruitmentDrive {args.drive_id} not found.")

    eligible_rows = ctx.db.scalars(
        select(EligibilityResult)
        .where(
            EligibilityResult.drive_id == drive.id,
            EligibilityResult.is_eligible.is_(True),
        )
        .limit(args.limit)
    ).all()

    # Apply saved long-term notification_template preference if configured
    template_mem = ctx.db.scalar(
        select(AgentMemory)
        .where(
            AgentMemory.memory_type == "notification_template",
            AgentMemory.run_id.is_(None),
        )
        .order_by(AgentMemory.id.desc())
    )
    tpl_content = template_mem.content if template_mem else {}
    subject_prefix = str(tpl_content.get("subject_prefix") or "Campus Placement Opportunity")
    footer = str(tpl_content.get("footer") or "")

    created_ids: list[int] = []
    for elig in eligible_rows:
        student = ctx.db.scalar(select(Student).where(Student.id == elig.student_id))
        if student is None:
            continue

        existing_notif = ctx.db.scalar(
            select(Notification).where(
                Notification.drive_id == drive.id,
                Notification.student_id == student.id,
                Notification.run_id == ctx.run_id,
            )
        )
        if existing_notif is not None:
            created_ids.append(existing_notif.id)
            continue

        body_text = (
            f"Dear {student.full_name} ({student.registration_number}),\n\n"
            f"You meet the deterministic eligibility criteria (CGPA {student.cgpa}, "
            f"Department {student.department}) for {drive.title}.\n"
            f"Registration deadline: {drive.registration_deadline or 'Check portal'}.\n"
        )
        if footer:
            body_text = f"{body_text}\n{footer}\n"

        notif = Notification(
            drive_id=drive.id,
            student_id=student.id,
            run_id=ctx.run_id,
            channel="email",
            recipient_email=student.email,
            subject=f"{subject_prefix}: {drive.title}",
            body=body_text,
            status="draft",
            is_dry_run=True,
        )
        ctx.db.add(notif)
        ctx.db.flush()
        created_ids.append(notif.id)

    return GenerateNotificationDraftsOutput(
        drive_id=drive.id,
        drafts_created=len(created_ids),
        notification_ids=created_ids,
    )


PROPOSED_EXTERNAL_ACTIONS = [
    "send_approved_email",
    "update_google_sheet",
    "create_calendar_event",
    "schedule_deadline_reminder",
]


def compute_approval_payload_hash(
    *,
    drive_id: int,
    requirement_version: int,
    recipients: list[str],
    proposed_actions: list[str] | None = None,
) -> str:
    """Compute canonical SHA-256 hash binding approval to exact payload, recipients, and version."""
    canonical = json.dumps(
        {
            "drive_id": drive_id,
            "requirement_version": requirement_version,
            "recipients": sorted(recipients),
            "proposed_actions": sorted(proposed_actions or PROPOSED_EXTERNAL_ACTIONS),
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def tool_request_human_approval(
    ctx: ToolContext, args: RequestHumanApprovalInput
) -> RequestHumanApprovalOutput:
    """Create a pending human-in-the-loop ApprovalRequest with full action preview and hash binding."""
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is None:
        raise ValueError(f"RecruitmentDrive {args.drive_id} not found.")

    elig_rows = ctx.db.scalars(
        select(EligibilityResult).where(EligibilityResult.drive_id == drive.id)
    ).all()
    elig_summary = {
        "eligible_count": sum(1 for r in elig_rows if r.decision == "ELIGIBLE"),
        "not_eligible_count": sum(1 for r in elig_rows if r.decision == "NOT_ELIGIBLE"),
        "needs_review_count": sum(1 for r in elig_rows if r.decision == "NEEDS_REVIEW"),
    }

    drafts = ctx.db.scalars(
        select(Notification).where(
            Notification.drive_id == args.drive_id,
            Notification.run_id == ctx.run_id,
        )
    ).all()
    sample_notif = (
        {"subject": drafts[0].subject, "body_preview": drafts[0].body[:300]}
        if drafts
        else {"subject": f"Campus Placement Opportunity: {drive.title}", "body_preview": "No eligible drafts."}
    )
    recipients = list(ctx.input_payload.get("test_recipients") or [])
    payload_hash = compute_approval_payload_hash(
        drive_id=drive.id,
        requirement_version=drive.requirement_version,
        recipients=recipients,
    )

    approval = ApprovalRequest(
        run_id=ctx.run_id,
        drive_id=args.drive_id,
        action_type=args.action_type,
        payload_hash=payload_hash,
        requirement_version=drive.requirement_version,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        payload_preview={
            "summary": args.summary,
            "recruitment_details": {
                "drive_code": drive.drive_code,
                "title": drive.title,
                "job_role": drive.job_role,
                "min_cgpa": str(drive.min_cgpa),
                "max_backlogs": drive.max_backlogs,
                "allowed_departments": drive.allowed_departments or [],
                "requirement_version": drive.requirement_version,
            },
            "proposed_actions": PROPOSED_EXTERNAL_ACTIONS,
            "recipient_list": recipients,
            "notification_content": sample_notif,
            "draft_notification_count": len(drafts),
            "data_being_shared": "Recruitment drive summary, eligible counts, and test recipient notification payload.",
            "destination": "Approved SMTP Test Recipients, Google Sheets, Google Calendar, APScheduler",
            "eligibility_summary": elig_summary,
            "reason_approval_required": "Outbound communications and external workspace updates require explicit placement officer approval.",
        },
        status="pending",
    )
    ctx.db.add(approval)
    ctx.db.flush()
    return RequestHumanApprovalOutput(approval_request_id=approval.id, status="pending")


async def tool_send_approved_email(
    ctx: ToolContext, args: SendApprovedEmailInput
) -> SendApprovedEmailOutput:
    """Send emails ONLY to approved test recipients via GmailAdapter."""
    approved_req = ctx.db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.run_id == ctx.run_id,
            ApprovalRequest.status == "approved",
        )
    )
    if approved_req is None:
        raise PermissionError("Cannot send emails without an approved ApprovalRequest.")

    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    recipients = args.test_recipients or ctx.input_payload.get("test_recipients") or []
    adapter = GmailAdapter()

    drafts = ctx.db.scalars(
        select(Notification).where(
            Notification.drive_id == args.drive_id,
            Notification.run_id == ctx.run_id,
        )
    ).all()

    sent_recipients: list[str] = []
    any_simulated = adapter.mode.value == "TEST_MODE"

    for recipient in recipients:
        idem_key = f"run-{ctx.run_uuid}-drive-{args.drive_id}-{recipient.lower()}"
        try:
            res = await adapter.send_notification(
                recipient=recipient,
                subject=f"[PlacementOps] {drive.title if drive else 'Recruitment Drive'}",
                body=f"Approved recruitment notification for drive {args.drive_id}.",
                idempotency_key=idem_key,
            )
            sent_recipients.append(res.recipient)
            any_simulated = any_simulated or res.simulated
        except IntegrationError as exc:
            if exc.retryable:
                raise RecoverableToolError(str(exc)) from exc
            raise

    now_utc = datetime.now(timezone.utc)
    for notif in drafts:
        notif.status = "dry_run_sent" if any_simulated else "sent"
        notif.is_dry_run = any_simulated
        notif.sent_at = now_utc

    return SendApprovedEmailOutput(
        drive_id=args.drive_id,
        sent_count=len(sent_recipients) if sent_recipients else len(drafts),
        dry_run=any_simulated,
        recipients=sent_recipients,
    )


async def tool_update_google_sheet(
    ctx: ToolContext, args: UpdateGoogleSheetInput
) -> UpdateGoogleSheetOutput:
    """Update recruitment drive tracking in Google Sheets via SheetsAdapter."""
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is None:
        raise ValueError(f"RecruitmentDrive {args.drive_id} not found.")

    elig_count = len(
        ctx.db.scalars(
            select(EligibilityResult).where(
                EligibilityResult.drive_id == drive.id,
                EligibilityResult.decision == "ELIGIBLE",
            )
        ).all()
    )
    adapter = SheetsAdapter()
    try:
        res = await adapter.upsert_drive_summary(
            drive_code=drive.drive_code,
            row_values=[
                drive.drive_code,
                drive.title,
                drive.job_role,
                str(drive.min_cgpa),
                elig_count,
                drive.status,
            ],
            existing_row_id=drive.google_sheet_row_id,
        )
    except IntegrationError as exc:
        if exc.retryable:
            raise RecoverableToolError(str(exc)) from exc
        raise

    drive.google_sheet_row_id = res.sheet_row_id
    return UpdateGoogleSheetOutput(drive_id=drive.id, sheet_row_id=res.sheet_row_id, mode=res.mode)


async def tool_create_calendar_event(
    ctx: ToolContext, args: CreateCalendarEventInput
) -> CreateCalendarEventOutput:
    """Create recruitment calendar event via CalendarAdapter."""
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is None:
        raise ValueError(f"RecruitmentDrive {args.drive_id} not found.")

    start_dt = drive.drive_date or drive.registration_deadline or (
        datetime.now(timezone.utc) + timedelta(days=7)
    )
    end_dt = start_dt + timedelta(hours=2)
    adapter = CalendarAdapter()
    try:
        res = await adapter.create_or_update_event(
            event_key=drive.drive_code,
            summary=f"Campus Drive: {drive.title}",
            start_iso=start_dt.isoformat(),
            end_iso=end_dt.isoformat(),
            description=f"Role: {drive.job_role} | Min CGPA: {drive.min_cgpa}",
            existing_event_id=drive.calendar_event_id,
        )
    except IntegrationError as exc:
        if exc.retryable:
            raise RecoverableToolError(str(exc)) from exc
        raise

    drive.calendar_event_id = res.calendar_event_id
    return CreateCalendarEventOutput(
        drive_id=drive.id, calendar_event_id=res.calendar_event_id, mode=res.mode
    )


async def tool_schedule_deadline_reminder(
    ctx: ToolContext, args: ScheduleDeadlineReminderInput
) -> ScheduleDeadlineReminderOutput:
    """Persist a background deadline monitoring job in scheduled_jobs."""
    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is None:
        raise ValueError(f"RecruitmentDrive {args.drive_id} not found.")

    job_key = f"deadline-monitor-drive-{drive.id}"
    next_run = datetime.now(timezone.utc) + timedelta(minutes=15)
    existing = ctx.db.scalar(select(ScheduledJob).where(ScheduledJob.job_key == job_key))
    if existing is None:
        ctx.db.add(
            ScheduledJob(
                job_key=job_key,
                job_type="deadline_reminder",
                drive_id=drive.id,
                run_id=ctx.run_id,
                cron_or_interval="interval:15m",
                next_run_at=next_run,
                status="active",
                payload={"drive_code": drive.drive_code},
            )
        )
    else:
        existing.next_run_at = next_run
        existing.status = "active"

    return ScheduleDeadlineReminderOutput(
        drive_id=drive.id,
        scheduled_job_key=job_key,
        next_run_at=next_run.isoformat(),
    )


async def tool_verify_execution(
    ctx: ToolContext, args: VerifyExecutionInput
) -> VerifyExecutionOutput:
    """Verify all required workflow artifacts exist in DB before completing a run."""
    passed: list[str] = []
    failed: list[str] = []

    drive = ctx.db.scalar(
        select(RecruitmentDrive).where(RecruitmentDrive.id == args.drive_id)
    )
    if drive is not None:
        passed.append("drive_persisted")
    else:
        failed.append("drive_persisted")

    elig_count = len(
        ctx.db.scalars(
            select(EligibilityResult).where(EligibilityResult.drive_id == args.drive_id)
        ).all()
    )
    if elig_count > 0:
        passed.append("eligibility_evaluated")
    else:
        failed.append("eligibility_evaluated")

    approved = ctx.db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.run_id == ctx.run_id,
            ApprovalRequest.status == "approved",
        )
    )
    if approved is not None:
        passed.append("human_approval_recorded")
    else:
        failed.append("human_approval_recorded")

    if drive and drive.google_sheet_row_id:
        passed.append("google_sheet_updated")
    else:
        failed.append("google_sheet_updated")

    if drive and drive.calendar_event_id:
        passed.append("calendar_event_created")
    else:
        failed.append("calendar_event_created")

    job = ctx.db.scalar(
        select(ScheduledJob).where(ScheduledJob.drive_id == args.drive_id)
    )
    if job is not None:
        passed.append("deadline_monitor_scheduled")
    else:
        failed.append("deadline_monitor_scheduled")

    return VerifyExecutionOutput(
        verified=len(failed) == 0,
        checks_passed=passed,
        checks_failed=failed,
    )


async def tool_generate_execution_report(
    ctx: ToolContext, args: GenerateExecutionReportInput
) -> GenerateExecutionReportOutput:
    """Generate final auditable execution report from persisted records."""
    eligible_count = len(
        ctx.db.scalars(
            select(EligibilityResult).where(
                EligibilityResult.drive_id == args.drive_id,
                EligibilityResult.is_eligible.is_(True),
            )
        ).all()
    )
    sent_notifs = len(
        ctx.db.scalars(
            select(Notification).where(
                Notification.drive_id == args.drive_id,
                Notification.run_id == ctx.run_id,
                Notification.status.in_(["sent", "dry_run_sent"]),
            )
        ).all()
    )

    report = GenerateExecutionReportOutput(
        run_uuid=ctx.run_uuid,
        drive_id=args.drive_id,
        status="VERIFIED",
        eligible_students=eligible_count,
        notifications_sent=sent_notifs,
        verified=True,
        summary=(
            f"Run {ctx.run_uuid} completed for drive {args.drive_id}: "
            f"{eligible_count} eligible students, {sent_notifs} notifications processed."
        ),
    )

    existing_mem = ctx.db.scalar(
        select(AgentMemory).where(
            AgentMemory.run_id == ctx.run_id,
            AgentMemory.memory_key == "execution_report",
        )
    )
    if existing_mem is None:
        ctx.db.add(
            AgentMemory(
                run_id=ctx.run_id,
                drive_id=args.drive_id,
                memory_key="execution_report",
                memory_type="report",
                content=report.model_dump(),
            )
        )
    else:
        existing_mem.content = report.model_dump()

    return report


def build_default_tool_registry() -> ToolRegistry:
    """Construct the approved PlacementOps ToolRegistry with all 12 typed tools."""
    registry = ToolRegistry()

    registry.register(
        ToolDefinition(
            name="extract_recruitment_details",
            description="Load extracted recruitment details for an ingested document.",
            input_schema=ExtractRecruitmentInput,
            output_schema=ExtractRecruitmentOutput,
            handler=tool_extract_recruitment_details,
        )
    )
    registry.register(
        ToolDefinition(
            name="validate_recruitment_details",
            description="Validate extracted requirements and persist Company & RecruitmentDrive.",
            input_schema=ValidateRecruitmentInput,
            output_schema=ValidateRecruitmentOutput,
            handler=tool_validate_recruitment_details,
            required_prior_tools=("extract_recruitment_details",),
        )
    )
    registry.register(
        ToolDefinition(
            name="search_student_database",
            description="Search synthetic student database by department and batch.",
            input_schema=SearchStudentDatabaseInput,
            output_schema=SearchStudentDatabaseOutput,
            handler=tool_search_student_database,
            required_prior_tools=("validate_recruitment_details",),
        )
    )
    registry.register(
        ToolDefinition(
            name="evaluate_student_eligibility",
            description="Run deterministic eligibility rules for a recruitment drive.",
            input_schema=EvaluateEligibilityInput,
            output_schema=EvaluateEligibilityOutput,
            handler=tool_evaluate_student_eligibility,
            required_prior_tools=("validate_recruitment_details", "search_student_database"),
        )
    )
    registry.register(
        ToolDefinition(
            name="generate_notification_drafts",
            description="Generate personalized draft notifications for eligible students.",
            input_schema=GenerateNotificationDraftsInput,
            output_schema=GenerateNotificationDraftsOutput,
            handler=tool_generate_notification_drafts,
            required_prior_tools=("evaluate_student_eligibility",),
        )
    )
    registry.register(
        ToolDefinition(
            name="request_human_approval",
            description="Pause workflow and request placement officer approval before outbound emails.",
            input_schema=RequestHumanApprovalInput,
            output_schema=RequestHumanApprovalOutput,
            handler=tool_request_human_approval,
            required_prior_tools=("generate_notification_drafts",),
        )
    )
    registry.register(
        ToolDefinition(
            name="send_approved_email",
            description="Send recruitment notifications after placement officer approval.",
            input_schema=SendApprovedEmailInput,
            output_schema=SendApprovedEmailOutput,
            handler=tool_send_approved_email,
            requires_approval=True,
            required_prior_tools=("request_human_approval",),
        )
    )
    registry.register(
        ToolDefinition(
            name="update_google_sheet",
            description="Update Google Sheets recruitment tracker.",
            input_schema=UpdateGoogleSheetInput,
            output_schema=UpdateGoogleSheetOutput,
            handler=tool_update_google_sheet,
            requires_approval=True,
            required_prior_tools=("validate_recruitment_details", "request_human_approval"),
        )
    )
    registry.register(
        ToolDefinition(
            name="create_calendar_event",
            description="Create recruitment drive event in Google Calendar.",
            input_schema=CreateCalendarEventInput,
            output_schema=CreateCalendarEventOutput,
            handler=tool_create_calendar_event,
            requires_approval=True,
            required_prior_tools=("validate_recruitment_details", "request_human_approval"),
        )
    )
    registry.register(
        ToolDefinition(
            name="schedule_deadline_reminder",
            description="Schedule background deadline monitoring job.",
            input_schema=ScheduleDeadlineReminderInput,
            output_schema=ScheduleDeadlineReminderOutput,
            handler=tool_schedule_deadline_reminder,
            requires_approval=True,
            required_prior_tools=("validate_recruitment_details", "request_human_approval"),
        )
    )
    registry.register(
        ToolDefinition(
            name="verify_execution",
            description="Verify all required workflow actions succeeded before completion.",
            input_schema=VerifyExecutionInput,
            output_schema=VerifyExecutionOutput,
            handler=tool_verify_execution,
            required_prior_tools=(
                "send_approved_email",
                "update_google_sheet",
                "create_calendar_event",
                "schedule_deadline_reminder",
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="generate_execution_report",
            description="Generate final auditable execution report.",
            input_schema=GenerateExecutionReportInput,
            output_schema=GenerateExecutionReportOutput,
            handler=tool_generate_execution_report,
            required_prior_tools=("verify_execution",),
        )
    )
    return registry
