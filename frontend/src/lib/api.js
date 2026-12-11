const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function handleJsonResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed with status ${response.status}`);
  }
  return data;
}

export async function fetchHealthStatus(signal) {
  const response = await fetch(`${API_BASE_URL}/api/v1/health`, { signal });
  return handleJsonResponse(response);
}

export async function ingestPastedEmail(payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/paste`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function ingestPdfDocument(file) {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/upload-pdf`, {
    method: "POST",
    body: formData,
  });
  return handleJsonResponse(response);
}

export async function ingestFromGmail(payload) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/gmail`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function listIngestedDocuments(limit = 10) {
  const response = await fetch(`${API_BASE_URL}/api/v1/ingestion/documents?limit=${limit}`);
  return handleJsonResponse(response);
}

export async function listDrives() {
  const response = await fetch(`${API_BASE_URL}/api/v1/eligibility/drives`);
  return handleJsonResponse(response);
}

export async function evaluateDrive(driveId, previewOnly = false) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/evaluate?preview_only=${previewOnly}`,
    { method: "POST" }
  );
  return handleJsonResponse(response);
}

export async function getDriveEligibilityResults(driveId, decision = "") {
  const qs = decision ? `?decision=${encodeURIComponent(decision)}` : "";
  const response = await fetch(
    `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/results${qs}`
  );
  return handleJsonResponse(response);
}

export function getEligibilityCsvUrl(driveId) {
  return `${API_BASE_URL}/api/v1/eligibility/drives/${driveId}/export-csv`;
}

export async function listApprovals(statusFilter = "") {
  const qs = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals${qs}`);
  return handleJsonResponse(response);
}

export async function listApprovalAuditHistory() {
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals/audit-history`);
  return handleJsonResponse(response);
}

export async function decideApproval(approvalId, payload, bearerToken) {
  const headers = { "Content-Type": "application/json" };
  if (bearerToken) {
    headers.Authorization = `Bearer ${bearerToken}`;
  }
  const response = await fetch(`${API_BASE_URL}/api/v1/approvals/${approvalId}/decide`, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function fetchIntegrationsStatus() {
  const response = await fetch(`${API_BASE_URL}/api/v1/integrations/status`);
  return handleJsonResponse(response);
}

export async function listMemories(token) {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return handleJsonResponse(response);
}

export async function upsertMemory(key, payload, token) {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory/${encodeURIComponent(key)}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse(response);
}

export async function deleteMemory(key, token) {
  const response = await fetch(`${API_BASE_URL}/api/v1/memory/${encodeURIComponent(key)}`, {
    method: "DELETE",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return handleJsonResponse(response);
}

export async function listWorkerJobs() {
  const response = await fetch(`${API_BASE_URL}/api/v1/worker/jobs`);
  return handleJsonResponse(response);
}

export async function triggerWorkerTick() {
  const response = await fetch(`${API_BASE_URL}/api/v1/worker/tick`, { method: "POST" });
  return handleJsonResponse(response);
}

export async function getRegistrationSummary(driveId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/registrations/drives/${driveId}/summary`);
  return handleJsonResponse(response);
}

export async function fetchSecurityEvents(token) {
  const response = await fetch(`${API_BASE_URL}/api/v1/security/events`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return handleJsonResponse(response);
}

export async function verifyAuditChainApi(token) {
  const response = await fetch(`${API_BASE_URL}/api/v1/security/audit-verify`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return handleJsonResponse(response);
}
