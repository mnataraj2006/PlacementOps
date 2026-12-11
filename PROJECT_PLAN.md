# PlacementOps — Project Plan

## Goal
Build an autonomous, auditable campus recruitment workflow agent for **Vlinder Beyond the Chat Box AI Agent Hackathon (Track 1: Autopilot)**.

## Primary 14-Step Autonomous Workflow
1. Receive a company recruitment email or recruitment document.
2. Extract structured recruitment requirements using an LLM.
3. Validate the extracted information.
4. Create an executable task plan.
5. Query the student database.
6. Identify eligible students with deterministic eligibility rules.
7. Generate personalized recruitment notifications.
8. Obtain placement officer approval.
9. Send actual emails to approved test recipients.
10. Update recruitment and student records.
11. Update Google Sheets.
12. Create a recruitment calendar event.
13. Monitor registration deadlines in the background.
14. Generate an auditable execution report.

## Implementation Phases

### Phase 1: Foundation (Current)
- Repository & folder architecture (`backend/`, `frontend/`, `docker-compose.yml`).
- FastAPI application skeleton with config management, structured logging, CORS, and `/api/v1/health` endpoint.
- SQLAlchemy 2.x + Alembic setup for MySQL connectivity.
- Replaceable `LLMProvider` interface + Gemini provider skeleton.
- APScheduler lifecycle foundation and JWT/RBAC security utilities.
- React + Vite + Tailwind CSS frontend shell with live backend/DB health status.
- Pytest baseline suite and Git commit history.

### Phase 2: Database Schema & Auth (Planned)
- Core models: `User`, `Student` (synthetic data), `RecruitmentDrive`, `WorkflowRun`, `WorkflowTask`, `ApprovalRequest`, `AuditLog`.
- Alembic initial migration and synthetic student seed script.
- JWT login & RBAC middleware (`placement_officer`, `coordinator`, `viewer`).

### Phase 3: Extraction, Validation & Deterministic Eligibility (Planned)
- Document/email ingestion endpoint + Gemini structured extraction with Pydantic validation.
- Deterministic eligibility engine (CGPA, backlog count, branch, graduation year).
- Executable task plan generator persisted to MySQL.

### Phase 4: Human-in-the-Loop Approval & Outbound Tools (Planned)
- Personalized notification drafting & approval queue UI.
- Bounded-retry SMTP email sender (approved test recipients only).
- Google Sheets tracker update & Google Calendar event creation.

### Phase 5: Background Monitoring, Recovery & Audit Reports (Planned)
- APScheduler persistent deadline monitoring & interrupted workflow resumption.
- Auditable execution report generator (UI + exportable summary).
- End-to-end integration tests and Docker Compose verification.
