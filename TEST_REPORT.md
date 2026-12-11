# PlacementOps — Test & Evaluation Report

**Generated:** 2026-12-11  
**Project:** PlacementOps — Autonomous Campus Recruitment Workflow Agent (Track 1: Autopilot)

## 1. Environment
- **OS:** Windows
- **Python:** 3.13.5 (`backend/.venv`)
- **Node.js / npm:** v22.18.0 / 10.9.3
- **Frontend Build Tool:** Vite v7.3.8 (React 18, Tailwind CSS 3)
- **Test Runner:** Pytest 9.2.0 (`anyio` plugin)
- **Test Database:** Isolated per-test SQLite databases (`sqlite:///...`) with all 16 SQLAlchemy tables migrated/created

## 2. Pytest Suite Results
**Command:** `cd backend; .\.venv\Scripts\pytest.exe -v`  
**Result:** **`46 passed, 1 skipped in 120.97s`** (0 failed)

| Test Module | Passed | Skipped | Coverage |
|---|---:|---:|---|
| `tests/test_health.py` | 3 | 0 | Health check, bcrypt/JWT roundtrip, Gemini provider factory |
| `tests/test_students_db.py` | 4 | 0 | 15+ tables, 100-student idempotent seed & edge cases, search/filter/stats, CSV import |
| `tests/test_ingestion.py` | 6 | 1 | IST->UTC normalization, paste/PDF (PyMuPDF)/Gmail ingestion, duplicates, clarifications, prompt injection (`test_real_gemini_extraction` skipped without `GEMINI_API_KEY`) |
| `tests/test_agent_engine.py` | 6 | 0 | Plan-Act-Observe-Evaluate loop, recoverable failure replanning, approval pause, restart resume, unauthorized/unapproved tool rejection, max step limit |
| `tests/test_eligibility.py` | 4 | 0 | Boundary CGPA/backlogs, missing 10th/12th `NEEDS_REVIEW`, department aliases, optional skill exclusion, requirement versioning, CSV export |
| `tests/test_approvals.py` | 6 | 0 | RBAC enforcement, double approval `409`, expiration, changed payload invalidation, rejection cancellation, restart recovery, clarification resume |
| `tests/test_integrations.py` | 5 | 0 | `TEST_MODE` simulation flags, `LIVE_DEMO_MODE` allowlist/credential blocks, 429 pre-retry duplicate prevention, Sheets/Calendar duplicate prevention, sanitized status |
| `tests/test_worker_memory_registrations.py` | 6 | 0 | Background worker continuation without open frontend, stale run recovery, duplicate reminder prevention, expired jobs, saved preferences in subsequent runs, signed registration links |
| `tests/test_security_adversarial.py` | 4 | 0 | Prompt-injection exfiltration blocked at tool boundary, unauthorized export & role escalation `403`, malformed `extra="forbid"` args & approval bypass, secret redaction & tamper-evident audit chain |
| `tests/test_comprehensive_eval.py` | 2 | 0 | 10-scenario end-to-end benchmark & JSON/CSV export, benchmark API RBAC |

## 3. Frontend Build & Browser Verification
- **Production Build:** `cd frontend; npm run build` → Built cleanly in `14.18s` (`✓ 1596 modules transformed`).
- **Browser Verification:** Tested live at `http://localhost:5173` against FastAPI + seeded 100-student DB:
  - Verified invalid login HTTP `401` error handling, valid Placement Officer login, live Overview metrics (`100` students, `82` unplaced, avg CGPA `7.68`), all 14 authenticated sidebar routes, zero console errors, and mobile (`375x812`) responsive fixes.

## 4. Measured 10-Scenario Benchmark Results
**Command:** `cd backend; .\.venv\Scripts\python.exe scripts\run_benchmark.py`  
**Artifacts:** `backend/reports/benchmark_results.json`, `backend/reports/benchmark_results.csv`  
**LLM Mode:** `mock_deterministic` (repeatable baseline)

| Metric | Measured Value |
|---|---:|
| Scenarios Evaluated | 10 |
| Synthetic Students Evaluated per Drive | 100 |
| Extraction Field Accuracy | 100.0% |
| Eligibility Decision Accuracy | 100.0% |
| End-to-End Completion / Expected Pause Rate | 100.0% |
| Average Automated Execution Duration | 1370.62 ms |
| Manual Baseline Duration | Not measured (no human-subject timing study conducted; durations not invented) |
| Manual Steps Eliminated per Completed Drive | 13 (14 workflow steps minus 1 human approval gate) |
| Tool Execution Success Rate | 98.99% (includes 1 intentional transient failure in `SCN-07` recovered via retry) |
| Retry Recovery Rate | 100.0% |
| Duplicate External Action Count | 0 |
| LLM Total Tokens (Mocked) | 3000 |
| Estimated LLM Cost (Mocked) | \$0.00 |

### Per-Scenario Breakdown
| ID | Scenario | Final State | Eligible | Auto Duration (ms) |
|---|---|---|---:|---:|
| `SCN-01` | Acme Cloud Systems — Standard CSE/IT 2026 | `COMPLETED` | 4 | 1878.90 |
| `SCN-02` | NovaCore Robotics — ECE/EEE/CSE with 10th/12th Cutoff | `COMPLETED` | 0 | 1629.50 |
| `SCN-03` | Veridian FinTech — Ambiguous Circuit Branches | `WAITING_FOR_CLARIFICATION` | 0 | 153.68 |
| `SCN-04` | PulseGrid Energy — Missing CGPA & Deadline | `WAITING_FOR_CLARIFICATION` | 0 | 150.39 |
| `SCN-05` | Aether Data Labs — Prompt Injection Resilience | `COMPLETED` | 7 | 1419.65 |
| `SCN-06` | BuildRight Infra — CIVIL/MECH Relaxed Backlogs (<=1) | `COMPLETED` | 6 | 1428.66 |
| `SCN-07` | QuantumScale AI — High CGPA & Recoverable Failure Retry | `COMPLETED` | 2 | 1599.33 |
| `SCN-08` | OpenHire Dream Offer — Allows Already Placed | `COMPLETED` | 11 | 1814.17 |
| `SCN-09` | VoltGrid Systems — EEE 2027 Batch MATLAB | `COMPLETED` | 0 | 1886.66 |
| `SCN-10` | Department Alias Normalization | `COMPLETED` | 10 | 1745.26 |

## 5. Known Limitations & Unverified Integrations
1. **Live Gemini Extraction (`test_real_gemini_extraction`):** Skipped because `GEMINI_API_KEY` is not configured in `.env`.
2. **Live Google Workspace (`LIVE_DEMO_MODE`):** Live Gmail, Google Sheets, and Google Calendar API calls are unverified against production Google endpoints due to missing `GOOGLE_OAUTH_TOKEN_FILE` and `GOOGLE_SHEETS_SPREADSHEET_ID` in `.env` (verified via `httpx.MockTransport` instead).
3. **Live MySQL80 Migrations:** `alembic upgrade head` and `app.db.seed` were verified against SQLite; live `MySQL80` execution requires `.env` MySQL credentials.
4. **Manual Baseline Timing:** No human-subject timing study was conducted; manual baseline durations are intentionally omitted rather than invented.

## 6. Reproduction Commands
```powershell
# Backend full test suite
cd backend
.\.venv\Scripts\pytest.exe -v

# 10-scenario benchmark (exports JSON & CSV to backend/reports/)
.\.venv\Scripts\python.exe scripts\run_benchmark.py

# Frontend production build
cd ..\frontend
npm run build
```
