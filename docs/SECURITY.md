# PlacementOps Security Architecture & Controls

## 1. Authentication & Least-Privilege RBAC
- Passwords hashed with `bcrypt`.
- Stateless JWT (`HS256`) with explicit role claims: `placement_officer`, `coordinator`, `student`, `auditor`, `viewer`.
- Every protected route enforces `require_roles(...)` in FastAPI dependencies:
  - `placement_officer`: Full workflow control, approvals, CSV import/export, requirement updates, worker ticks.
  - `auditor`: Read-only access to student stats, runs, approvals, jobs, and security audit verification.
  - `student`: Registration confirmation via signed, expiring JWT links only; blocked from admin/export endpoints (`403`).

## 2. Agent Tool Checkpoint & Prompt Injection Defense
- **Boundary Enforcement:** Restrictions are enforced in Python (`ToolRegistry` & `AgentEngine`), never relying solely on LLM prompts or keyword filters.
- **Allowlist & Strict Schemas:** Only 12 registered tools are callable; all inputs use `extra="forbid"` Pydantic models.
- **Approval & Dependency Gating:** External tools (`send_approved_email`, `update_google_sheet`, `create_calendar_event`, `schedule_deadline_reminder`) require prior `request_human_approval` AND an `approved`, non-expired, payload-hash-bound `ApprovalRequest`.
- **Prompt Injection Defense:** Untrusted recruitment documents are wrapped in `<<<UNTRUSTED_RECRUITMENT_DOCUMENT>>>` delimiters. Even if an injection instructs the LLM to export the student database to an external email, `ToolRegistry` has no database-export tool, `send_approved_email` requires officer approval, and `LIVE_DEMO_MODE` blocks any recipient outside `LIVE_RECIPIENT_ALLOWLIST`.

## 3. Data Protection & Tamper-Evident Audit Chain
- Sensitive keys (`password`, `secret`, `token`, `api_key`, `authorization`) are redacted before logging to `ToolExecutionLog` or `AuditLog`.
- `AuditLog` entries form a SHA-256 hash chain (`prev_hash` -> `record_hash`) verifiable via `GET /api/v1/security/audit-verify`.
- HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`) are attached to every response.

## 4. Remaining Security Limitations (Honest Assessment)
1. **Hash Chain Anchoring:** `AuditLog` hash chaining detects single-row tampering in the database, but an attacker with direct privileged SQL write access to the database could recompute the entire chain unless hashes are periodically anchored to an external append-only/WORM store.
2. **JWT Revocation:** Access tokens are stateless and expire after `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`; a centralized token revocation list (e.g., Redis) is not yet implemented.
3. **Distributed Rate Limiting:** Execution budgets (`max_steps`) and bounded retries are enforced per run/adapter; edge HTTP rate limiting (e.g., nginx/API gateway) is recommended for public internet deployment.
4. **Malware Scanning:** Uploaded PDFs are validated by extension, size (5 MB), and `%PDF-` signature via PyMuPDF, without an external antivirus/CDR engine.
