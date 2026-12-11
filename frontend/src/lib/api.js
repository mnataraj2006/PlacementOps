const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_STORAGE_KEY = "placementops_jwt";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function authHeaders(extra = {}) {
  const token = getStoredToken();
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  };
}

async function handleJsonResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
        : `Request failed with status ${response.status}`;
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }
  return data;
}

// --- Auth ---
export async function loginUser(email, password) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return handleJsonResponse(response);
}

export async function fetchCurrentUser() {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

// --- Health ---
export async function fetchHealthStatus(signal) {
  const response = await fetch(`${API_BASE_URL}/api/v1/health`, { signal });
  return handleJsonResponse(response);
}

// --- Students ---
export async function listStudents(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== "" && v !== null && v !== undefined) qs.set(k, String(v));
  });
  const response = await fetch(`${API_BASE_URL}/api/v1/students?${qs.toString()}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function fetchStudentStats() {
  const response = await fetch(`${API_BASE_URL}/api/v1/students/stats`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function fetchStudentDetail(studentId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/students/${studentId}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function importStudentsCsv(file) {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE_URL}/api/v1/students/import-csv`, {
    method: "POST",
    headers: authHeaders(),
    body: formData,
  });
  return handleJsonResponse(response);
}

// --- Ingestion ---
export async function ingestPastedEmail(payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/paste`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function ingestPdfDocument(file) {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/upload-pdf`, {
    method: "POST",
    headers: authHeaders(),
    body: formData,
  });
  return handleJsonResponse(response);
}

export async function ingestFromGmail(payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/gmail`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function listIngestedDocuments(limit = 50) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/documents?limit=${limit}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

// --- Eligibility & Drives ---
export async function listDrives() {
  const response = await fetch(`${API_BASE_URL}/api/v1/eligibility/drives`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function evaluateDrive(driveId, previewOnly = false) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/evaluate?preview_only=${previewOnly}`,
    { method: "POST", headers: authHeaders() }
  );
  return handleJsonResponse(response);
}

export async function getDriveEligibilityResults(driveId, decision = "") {
  const qs = decision ? `?decision=${encodeURIComponent(decision)}` : "";
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/results${qs}`,
    { headers: authHeaders() }
  );
  return handleJsonResponse(response);
}

export async function updateDriveRequirements(driveId, payload) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/requirements`,
    {
      method: "PATCH",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(payload),
    }
  );
  return handleJsonResponse(response);
}

export async function downloadEligibilityCsv(driveId) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/export-csv`,
    { headers: authHeaders() }
  );
  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || `CSV export failed (${response.status})`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `eligibility_drive_${driveId}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// --- Autonomous Agent ---
export async function startAgentRun(payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function listAgentRuns(limit = 30) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs?limit=${limit}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function getAgentRunDetail(runUuid) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs/${runUuid}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function resumeAgentRun(runUuid) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs/${runUuid}/resume`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function cancelAgentRun(runUuid) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs/${runUuid}/cancel`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function clarifyAgentRun(runUuid, payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/agent/runs/${runUuid}/clarify`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

// --- Approvals ---
export async function listApprovals(statusFilter = "") {
  const qs = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals${qs}`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function listApprovalAuditHistory() {
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals/audit-history`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function decideApproval(approvalId, payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals/${approvalId}/decide`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

// --- Registrations ---
export async function inviteStudentsForDrive(driveId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/registrations/drives/${driveId}/invite`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function confirmRegistrationToken(token) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/registrations/confirm?token=${encodeURIComponent(token)}`,
    { method: "POST" }
  );
  return handleJsonResponse(response);
}

export async function getRegistrationSummary(driveId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/registrations/drives/${driveId}/summary`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

// --- Worker & Integrations ---
export async function listWorkerJobs() {
  const response = await fetch(`${API_BASE_URL}/api/v1/worker/jobs`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function triggerWorkerTick() {
  const response = await fetch(`${API_BASE_URL}/api/v1/worker/tick`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function fetchIntegrationsStatus() {
  const response = await fetch(`${API_BASE_URL}/api/v1/integrations/status`);
  return handleJsonResponse(response);
}

// --- Memory ---
export async function listMemories() {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function upsertMemory(key, payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory/${encodeURIComponent(key)}`, {
    method: "PUT",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function deleteMemory(key) {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory/${encodeURIComponent(key)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

// --- Security ---
export async function fetchSecurityEvents() {
  const response = await fetch(`${API_BASE_URL}/api/v1/security/events`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function verifyAuditChainApi() {
  const response = await fetch(`${API_BASE_URL}/api/v1/security/audit-verify`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}

export async function fetchBenchmarkResults() {
  const response = await fetch(`${API_BASE_URL}/api/v1/security/benchmark`, {
    headers: authHeaders(),
  });
  return handleJsonResponse(response);
}
