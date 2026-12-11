# PlacementOps — Development Log

## Phase 1: Foundation Setup
- **Date:** 2026-12-11
- **Objectives:**
  - Inspect workspace and establish modular repository layout.
  - Set up FastAPI backend with MySQL/SQLAlchemy/Alembic, Pydantic settings, replaceable `LLMProvider` interface, JWT/RBAC utilities, APScheduler hooks, and `/api/v1/health` endpoint.
  - Set up React + Vite + Tailwind CSS frontend with API client and live system status dashboard shell.
  - Configure `.env.example`, `.gitignore`, and `docker-compose.yml`.
  - Verify backend tests (`pytest`), frontend build (`npm run build`), and live server health check.
- **Verification Results:**
  - `pytest -v`: `3 passed in 1.78s` (`test_health_endpoint_returns_valid_payload`, `test_password_hashing_and_jwt_roundtrip`, `test_llm_provider_factory_returns_gemini`).
  - `npm run build`: Built `dist/` cleanly in 17.87s (`vite v7.3.8`, 0 npm audit vulnerabilities).
  - Live FastAPI server (`http://127.0.0.1:8000/api/v1/health`): Returned HTTP 200 with `status: "degraded"` (expected without `.env` MySQL credentials), `scheduler_running: true`, `llm_provider: "gemini"`, `llm_configured: false`.
  - Live Vite dev server (`http://127.0.0.1:5173`): Returned HTTP 200.

## Phase 2: Database Schema, Migrations, Seed Data & Student APIs
- **Date:** 2026-12-11
- **Implemented:**
  - 15 SQLAlchemy ORM models with primary keys, foreign keys, unique constraints, indexes, and `created_at`/`updated_at` timestamps (`users`, `students`, `student_skills`, `companies`, `recruitment_drives`, `eligibility_results`, `agent_runs`, `agent_tasks`, `approval_requests`, `notifications`, `registrations`, `scheduled_jobs`, `tool_execution_logs`, `audit_logs`, `agent_memory`).
  - Alembic migration `ecdad74d6397_initial_schema_15_tables.py`.
  - Repository & service layer (`StudentRepository`, `StudentService`) with transaction management and validated CSV import.
  - Idempotent synthetic seeder (`app.db.seed`) generating 100 synthetic students across CSE, IT, ECE, EEE, MECH, and CIVIL with explicit edge cases (active backlogs, below-threshold CGPA, exact-threshold CGPA, placed/opted-out, missing optional data, multiple batches).
  - Student APIs: `GET /api/v1/students`, `GET /api/v1/students/stats`, `GET /api/v1/students/{student_id}`, `POST /api/v1/students/import-csv`.
- **Verification Results:**
  - `pytest -v`: `7 passed in 12.04s` (health, JWT/bcrypt, LLM provider, 15-table schema, seed idempotency + edge cases, student search/filter/stats/detail, CSV import validation).
  - `alembic upgrade head` + double-run `python -m app.db.seed` (verified against SQLite `verify_mig.db`): first run `created_students: 100, updated_students: 0`; second run `created_students: 0, updated_students: 100`.
  - Note: Live `MySQL80` migration execution requires local `.env` MySQL credentials to be configured.

## Phase 3: Recruitment Document Ingestion & AI Extraction
- **Date:** 2026-12-11
- **Implemented:**
  - `IngestedDocument` model (`ingested_documents`) + Alembic migration `f20d7e4ecdd6_add_ingested_documents_table.py`.
  - Three ingestion pathways: pasted email (`POST /api/v1/ingestion/paste`), PDF upload via PyMuPDF (`POST /api/v1/ingestion/upload-pdf`), and authorized Gmail interface (`POST /api/v1/ingestion/gmail`).
  - `GeminiProvider` structured JSON extraction with bounded retries, timeouts, token/latency tracking, and untrusted-document prompt-injection delimiters.
  - Epistemic distinction (`explicit_requirements`, `optional_preferences`, `missing_information`, `ambiguous_conditions`), field-level evidence (`excerpt`, `page_number`), SHA-256 duplicate detection, IST-to-UTC date normalization, and deterministic clarification request generation.
  - 5 synthetic recruitment documents (`app/data/synthetic_docs.py`).
  - React UI (`DocumentIngestionPanel`, `ExtractionReviewCard`) for email pasting, PDF uploading, Gmail fetching, and reviewing extracted requirements, evidence, and clarifications.
- **Verification Results:**
  - `pytest -v`: `13 passed, 1 skipped` (`test_real_gemini_extraction` skipped because `GEMINI_API_KEY` is not set in `.env`).
  - `npm run build` (`frontend/`): Built cleanly in 8.61s.

## Phase 4: Core Autonomous Agent Engine
- **Date:** 2026-12-11
- **Implemented:**
  - `WorkflowState` lifecycle enum (`PENDING`, `PLANNING`, `RUNNING`, `WAITING_FOR_CLARIFICATION`, `WAITING_FOR_APPROVAL`, `RETRYING`, `PARTIALLY_COMPLETED`, `COMPLETED`, `FAILED`, `CANCELLED`).
  - Allowlisted `ToolRegistry` with strict Pydantic `extra="forbid"` schemas, timeout enforcement, dependency ordering, and code-enforced human-approval gating for all 12 typed tools (`extract_recruitment_details`, `validate_recruitment_details`, `search_student_database`, `evaluate_student_eligibility`, `generate_notification_drafts`, `request_human_approval`, `send_approved_email`, `update_google_sheet`, `create_calendar_event`, `schedule_deadline_reminder`, `verify_execution`, `generate_execution_report`).
  - Bounded Plan-Act-Observe-Evaluate `AgentEngine` with persistent `AgentRun`/`AgentTask` state, replanning on `RecoverableToolError`, maximum step budget enforcement, and `ToolExecutionLog` traces (`justification`, `retry_count`, `duration_ms`, sanitized payloads) + Alembic migration `399607378350`.
  - Run inspection & control APIs (`/api/v1/agent/runs`, `/runs/{run_uuid}`, `/approve`, `/resume`, `/cancel`).
- **Verification Results:**
  - `pytest -v`: `19 passed, 1 skipped in 18.43s` (all 6 agent integration tests passed: full execution + approval/resume, recoverable failure replanning, approval pause, simulated process restart resume, unauthorized/unapproved tool rejection, and max step limit enforcement; `test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).

## Phase 5: Deterministic Student Eligibility Engine
- **Date:** 2026-12-11
- **Implemented:**
  - Extended `RecruitmentDrive` and `EligibilityResult` with `min_class_10_percentage`, `min_class_12_percentage`, `allow_already_placed`, `requirement_version`, `decision` (`ELIGIBLE`, `NOT_ELIGIBLE`, `NEEDS_REVIEW`), and `rule_outcomes` + Alembic migration `9f8ceaf9c525`.
  - Pure deterministic `evaluate_student_against_drive` rules in `app/services/eligibility/rules.py` covering department aliases, graduation batch, min CGPA, Class 10/12 percentages, active backlogs, explicit required skills (ignoring optional skills), and placement restrictions.
  - `EligibilityService` & API endpoints (`/api/v1/eligibility/drives`, `/evaluate`, `/results`, `/requirements`, `/export-csv`), integrated into `evaluate_student_eligibility` agent tool.
  - React `EligibilityPanel` UI for drive evaluation, decision filtering, rule-based reasons, and CSV export.
- **Verification Results:**
  - `pytest -v`: `23 passed, 1 skipped in 25.51s` (added 4 eligibility tests covering boundaries, missing data `NEEDS_REVIEW`, department aliases + optional skill exclusion, requirement versioning, LLM override resistance, and CSV export).
  - `npm run build` (`frontend/`): Built cleanly in 5.35s.

## Phase 6: Human-in-the-Loop Approval & Clarification System
- **Date:** 2026-12-11
- **Implemented:**
  - Extended `ApprovalRequest` with `payload_hash`, `requirement_version`, and `expires_at` + Alembic migration `dd2d7e50d672`.
  - Enforced approval gating on all external tools (`send_approved_email`, `update_google_sheet`, `create_calendar_event`, `schedule_deadline_reminder`) in `AgentEngine` with SHA-256 payload/recipient/version binding and expiration validation.
  - Added Approval Center APIs (`/api/v1/approvals`, `/audit-history`, `/{approval_id}/decide` with `PLACEMENT_OFFICER` RBAC, double-approval `409` protection, `approved`/`rejected`/`modifications_requested`/`cancelled` decisions, and `AuditLog` persistence) plus `POST /api/v1/agent/runs/{run_uuid}/clarify` for clarification resumption.
  - Built React `ApprovalCenterPanel` UI with action previews, RBAC token input, decision controls, and audit history.
- **Verification Results:**
  - `pytest -v`: `29 passed, 1 skipped in 36.34s` (added 6 approval/clarification tests covering unauthorized/coordinator RBAC rejection, double approval, expired approval, changed payload invalidation, rejection cancellation, restart recovery without restarting completed steps, and clarification resume; `test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).
  - `npm run build` (`frontend/`): Built cleanly in 5.48s.

## Phase 7: Real External Integrations (Gmail, Google Sheets, Google Calendar)
- **Date:** 2026-12-11
- **Implemented:**
  - Explicit `TEST_MODE` vs `LIVE_DEMO_MODE` separation in `app/core/config.py` and `.env.example`, plus `LIVE_RECIPIENT_ALLOWLIST` enforcement.
  - Resilient adapter layer (`app/services/integrations/base.py`, `gmail_adapter.py`, `sheets_adapter.py`, `calendar_adapter.py`) with explicit timeouts, error classification (`AUTH_ERROR`, `RATE_LIMIT`, `TRANSIENT`, `VALIDATION_ERROR`, `CONFIG_ERROR`), bounded retries, pre-retry provider verification, and duplicate-send/row/event prevention.
  - Connected all 3 adapters into the approved agent tool registry (`send_approved_email`, `update_google_sheet`, `create_calendar_event`).
  - Added sanitized `GET /api/v1/integrations/status` endpoint and React `IntegrationsPanel` UI.
  - Added Google Cloud Console & OAuth consent setup guide (`docs/GOOGLE_INTEGRATIONS_SETUP.md`).
- **Verification Results:**
  - `pytest -v`: `34 passed, 1 skipped in 37.20s` (added 5 integration tests covering `TEST_MODE` simulation flags, `LIVE_DEMO_MODE` allowlist/credential blocks, 429 pre-retry duplicate prevention, Sheets/Calendar duplicate prevention with `httpx.MockTransport`, and sanitized status endpoint; `test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).
  - `npm run build` (`frontend/`): Built cleanly in 5.39s.
  - **Blocked by missing credentials:** Live `LIVE_DEMO_MODE` execution against Google APIs is blocked until `GOOGLE_OAUTH_TOKEN_FILE`, `GOOGLE_SHEETS_SPREADSHEET_ID`, and `LIVE_RECIPIENT_ALLOWLIST` are configured in `.env`.

## Phase 8: Durable Background Worker, Scoped Long-Term Memory & Registration Tracking
- **Date:** 2026-12-11
- **Implemented:**
  - Extended `ScheduledJob` (`locked_by`, `locked_at`, `idempotency_key`, `retry_count`, `max_retries`, `expires_at`, `last_error`) and `AgentMemory` (`user_sub`) + Alembic migration `a224c39e86d8`.
  - Independent APScheduler background worker (`app/scheduler/worker.py`) with atomic job locking, stale lock/run recovery, expired job handling, idempotent deadline reminders, and `Asia/Kolkata` display helpers (`app/core/timezone.py`).
  - User-scoped long-term `MemoryService` & API (`/api/v1/memory`) rejecting credentials/PII, with `notification_template` preferences automatically applied in `tool_generate_notification_drafts`.
  - Signed, expiring JWT registration link module (`app/services/registration_service.py`, `/api/v1/registrations/*`) tracking invited, registered, and pending students.
  - React `MemoryAndJobsPanel` UI and `/api/v1/worker/*` inspection endpoints.
- **Verification Results:**
  - `pytest -v`: `40 passed, 1 skipped in 49.02s` (added 6 tests proving workflow continuation without open frontend, stale run restart recovery, duplicate reminder prevention, expired job handling, saved preference application in subsequent runs, and signed registration links + IST formatting; `test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).
  - `npm run build` (`frontend/`): Built cleanly in 5.37s.

## Phase 9: Security Implementation & Adversarial Testing
- **Date:** 2026-12-11
- **Implemented:**
  - Added `STUDENT` and `AUDITOR` RBAC roles (`app/core/security.py`), JWT login/me endpoints (`app/api/v1/auth.py`), and least-privilege `require_roles(...)` guards across all protected routes (`students`, `eligibility`, `agent`, `approvals`, `registrations`, `worker`).
  - Added HTTP security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) in `app/main.py`.
  - Implemented tamper-evident SHA-256 hash-chained `AuditLog` (`prev_hash`, `record_hash`) with sensitive-field redaction (`app/services/audit_service.py`) + Alembic migration `58156e7a73c7`.
  - Recorded `tool_call_blocked` security events in `AgentEngine` whenever unauthorized tools, malformed arguments, or approval bypasses are blocked at the tool boundary.
  - Added Security Event Dashboard API (`/api/v1/security/events`, `/audit-verify`), React `SecurityDashboardPanel`, and `docs/SECURITY.md` (with honest assessment of remaining limitations).
- **Verification Results:**
  - `pytest -v`: `44 passed, 1 skipped in 53.82s` (added 4 adversarial test suites covering prompt injection exfiltration blocked at tool boundary, unauthorized data export & role escalation, malformed tool arguments & approval bypass, secret redaction, duplicate email prevention, and tamper-evident audit chain detection; `test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).
  - `npm run build` (`frontend/`): Built cleanly in 5.44s.

## Phase 10: Complete Enterprise SaaS Frontend (15 Pages) & Browser Verification
- **Date:** 2026-12-11
- **Implemented:**
  - `AuthContext` & centralized JWT-authenticated API client (`frontend/src/lib/api.js`, `frontend/src/context/AuthContext.jsx`).
  - Enterprise navy/slate/blue `Layout` with grouped navigation and responsive mobile drawer.
  - All 15 operational and governance pages: `LoginPage`, `OverviewPage`, `StudentsPage`, `RecruitmentInboxPage`, `DriveDetailsPage`, `DocumentIngestionPanel` + `ExtractionReviewCard`, `EligibilityPanel`, `AgentMonitorPage` (live 2s polling showcase with goal, task plan, tool traces, sanitized outputs, decision summaries, approval/clarification pauses, retries, duration, and verification evidence), `ApprovalCenterPanel`, `RegistrationsPage`, `MemoryAndJobsPanel`, `IntegrationsPanel`, `SecurityDashboardPanel`, and `PerformanceEvidencePage`.
- **Browser & Build Verification:**
  - Headless browser testing at `http://localhost:5173` against live FastAPI + seeded 100-student DB verified: invalid login HTTP 401 error state, valid Placement Officer login, live Overview metrics (`100` students, `82` unplaced, avg CGPA `7.68`), all 14 authenticated sidebar routes, zero console errors, zero unexpected failed requests, and desktop (`1280x800`) layout.
  - Fixed 2 mobile (`375x812`) responsive defects discovered during browser testing (`Layout.jsx` header truncation and `SystemStatusCard.jsx` flex-wrap).
  - Final `npm run build` verified cleanly after fixes.

## Phase 11: Comprehensive Testing & Measurable Evaluation
- **Date:** 2026-12-11
- **Implemented:**
  - 10 synthetic benchmark scenarios (`app/data/benchmark_scenarios.py`) and repeatable benchmark script (`scripts/run_benchmark.py`) exporting `backend/reports/benchmark_results.json` and `benchmark_results.csv`.
  - `GET /api/v1/security/benchmark` endpoint and Evidence Dashboard integration in `PerformanceEvidencePage.jsx`.
  - Comprehensive evaluation tests (`tests/test_comprehensive_eval.py`) and `TEST_REPORT.md`.
- **Verification Results:**
  - `run_benchmark.py`: 10/10 scenarios passed (`100.0%` extraction field accuracy, `100.0%` eligibility accuracy across 100 students/drive, `100.0%` retry recovery, `0` duplicate external actions, `1370.62 ms` average automated duration, `13` manual steps eliminated per completed drive).
  - `pytest -v`: `46 passed, 1 skipped in 120.97s` (`test_real_gemini_extraction` skipped without `GEMINI_API_KEY`).
  - `npm run build`: Built cleanly in `14.18s`.
