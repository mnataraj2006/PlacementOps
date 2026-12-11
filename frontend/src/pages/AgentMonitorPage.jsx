import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  cancelAgentRun,
  clarifyAgentRun,
  getAgentRunDetail,
  listAgentRuns,
  listIngestedDocuments,
  resumeAgentRun,
  startAgentRun,
} from "../lib/api";

const STATE_BADGE = {
  PENDING: "bg-slate-700/40 text-slate-300 border-slate-600",
  PLANNING: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  RUNNING: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  WAITING_FOR_CLARIFICATION: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  WAITING_FOR_APPROVAL: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  RETRYING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  PARTIALLY_COMPLETED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  FAILED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  CANCELLED: "bg-slate-700/40 text-slate-400 border-slate-600",
};

const ACTIVE_STATES = new Set(["PENDING", "PLANNING", "RUNNING", "RETRYING"]);

export function AgentMonitorPage({ initialRunUuid, onOpenApprovals }) {
  const [runs, setRuns] = useState([]);
  const [docs, setDocs] = useState([]);
  const [selectedUuid, setSelectedUuid] = useState(initialRunUuid || "");
  const [detail, setDetail] = useState(null);
  const [newGoal, setNewGoal] = useState("Process campus recruitment drive end-to-end");
  const [newDocId, setNewDocId] = useState("");
  const [testRecipients, setTestRecipients] = useState("");
  const [clarifyJson, setClarifyJson] = useState(
    '{\n  "graduation_batch": [2026],\n  "min_cgpa": 7.0,\n  "allowed_active_backlogs": 0,\n  "registration_deadline": "2026-12-25T12:00:00Z"\n}'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (initialRunUuid) setSelectedUuid(initialRunUuid);
  }, [initialRunUuid]);

  const loadRunsAndDocs = useCallback(async () => {
    try {
      const [r, d] = await Promise.all([
        listAgentRuns(30),
        listIngestedDocuments(20).catch(() => ({ items: [] })),
      ]);
      setRuns(r);
      setDocs(d.items || []);
      if (!selectedUuid && r.length > 0) {
        setSelectedUuid(r[0].run_uuid);
      }
      if (!newDocId && d.items?.length > 0) {
        setNewDocId(String(d.items[0].id));
      }
    } catch (err) {
      setError(err.message);
    }
  }, [selectedUuid, newDocId]);

  const loadDetail = useCallback(async () => {
    if (!selectedUuid) return;
    try {
      const d = await getAgentRunDetail(selectedUuid);
      setDetail(d);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedUuid]);

  useEffect(() => {
    loadRunsAndDocs();
  }, [loadRunsAndDocs]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  // Reliable polling while run is actively executing
  useEffect(() => {
    if (!detail || !ACTIVE_STATES.has(detail.status)) return undefined;
    const timer = setInterval(() => {
      loadDetail();
    }, 2000);
    return () => clearInterval(timer);
  }, [detail, loadDetail]);

  async function handleStartRun(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const recipients = testRecipients
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const created = await startAgentRun({
        goal: newGoal.trim(),
        document_id: newDocId ? Number(newDocId) : null,
        max_steps: 20,
        test_recipients: recipients,
      });
      setSelectedUuid(created.run_uuid);
      setDetail(created);
      await loadRunsAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleResume() {
    if (!selectedUuid) return;
    setLoading(true);
    setError(null);
    try {
      setDetail(await resumeAgentRun(selectedUuid));
      await loadRunsAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleCancel() {
    if (!selectedUuid) return;
    setLoading(true);
    setError(null);
    try {
      setDetail(await cancelAgentRun(selectedUuid));
      await loadRunsAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleClarify() {
    if (!selectedUuid) return;
    setLoading(true);
    setError(null);
    try {
      const answers = JSON.parse(clarifyJson);
      setDetail(await clarifyAgentRun(selectedUuid, { answers, auto_resume: true }));
      await loadRunsAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const completedCount = detail ? detail.tasks.filter((t) => t.status === "completed").length : 0;
  const totalToolDurationMs = detail
    ? detail.tool_logs.reduce((acc, l) => acc + (l.duration_ms || 0), 0)
    : 0;
  const retryEvents = detail ? detail.tool_logs.filter((l) => l.retry_count > 0 || l.status === "retrying") : [];

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Bot className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">
                Autonomous Agent Execution Monitor
              </h2>
              <p className="text-xs text-slate-400">
                Bounded Plan-Act-Observe-Evaluate loop with live backend traces, approval pauses, and verification evidence.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={selectedUuid}
              onChange={(e) => setSelectedUuid(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 max-w-xs"
            >
              {runs.length === 0 ? (
                <option value="">No agent runs yet</option>
              ) : (
                runs.map((r) => (
                  <option key={r.run_uuid} value={r.run_uuid}>
                    {r.run_uuid.slice(0, 8)} • {r.status} ({r.current_step}/{r.total_steps})
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              onClick={loadDetail}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
              title="Refresh run trace"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <form onSubmit={handleStartRun} className="grid grid-cols-1 md:grid-cols-4 gap-3 pt-2 border-t border-slate-800">
          <input
            type="text"
            required
            value={newGoal}
            onChange={(e) => setNewGoal(e.target.value)}
            placeholder="Agent goal..."
            className="md:col-span-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          />
          <select
            value={newDocId}
            onChange={(e) => setNewDocId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          >
            <option value="">Select ingested document</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                Doc #{d.id}: {d.extracted_data?.company_name || d.source_subject || "Untitled"}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading || !newDocId}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            Start Autonomous Run
          </button>
          <input
            type="text"
            value={testRecipients}
            onChange={(e) => setTestRecipients(e.target.value)}
            placeholder="Approved test recipients (optional, comma-separated)"
            className="md:col-span-4 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-300"
          />
        </form>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}
      </section>

      {detail && (
        <>
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-xs text-slate-400">Goal</p>
                <h3 className="text-base font-semibold text-white">
                  {detail.input_payload?.goal || "Autonomous Recruitment Run"}
                </h3>
                <p className="text-xs text-slate-500 mt-1 font-mono">
                  Run UUID: {detail.run_uuid} • Drive ID: {detail.drive_id ?? "Pending"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`px-3 py-1 rounded-full text-xs font-medium border ${
                    STATE_BADGE[detail.status] || "bg-slate-800 text-slate-300"
                  }`}
                >
                  {detail.status}
                </span>
                <button
                  type="button"
                  onClick={handleResume}
                  disabled={loading}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                >
                  <RotateCcw className="h-3 w-3" /> Resume
                </button>
                <button
                  type="button"
                  onClick={handleCancel}
                  disabled={loading}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30"
                >
                  <XCircle className="h-3 w-3" /> Cancel
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Progress</p>
                <p className="text-lg font-semibold text-white">
                  {completedCount} / {detail.total_steps} steps
                </p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Current Step</p>
                <p className="text-lg font-semibold text-blue-300">#{detail.current_step}</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Tool Duration</p>
                <p className="text-lg font-semibold text-white">{totalToolDurationMs} ms</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Retry Events</p>
                <p className="text-lg font-semibold text-amber-300">{retryEvents.length}</p>
              </div>
            </div>

            {detail.status === "WAITING_FOR_APPROVAL" && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                <span className="text-amber-200 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-400" />
                  Execution paused at human-in-the-loop gate before external actions.
                </span>
                {onOpenApprovals && (
                  <button
                    type="button"
                    onClick={onOpenApprovals}
                    className="px-3 py-1.5 rounded-lg bg-amber-500 text-slate-950 font-semibold hover:bg-amber-400"
                  >
                    Review in Approval Center
                  </button>
                )}
              </div>
            )}

            {detail.status === "WAITING_FOR_CLARIFICATION" && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 space-y-2 text-xs">
                <p className="text-amber-200 font-medium">
                  Clarification Required — Provide missing fields (JSON) to resume:
                </p>
                <textarea
                  rows={4}
                  value={clarifyJson}
                  onChange={(e) => setClarifyJson(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 font-mono text-slate-100"
                />
                <button
                  type="button"
                  onClick={handleClarify}
                  className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-medium"
                >
                  Submit Clarifications & Resume
                </button>
              </div>
            )}

            {detail.output_summary && (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs space-y-1">
                <p className="font-semibold text-emerald-300 flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4" />
                  Verification Evidence & Execution Report
                </p>
                <p className="text-emerald-100">{detail.output_summary.summary}</p>
                <p className="text-emerald-300/80">
                  Verified: {String(detail.output_summary.verified)} • Eligible Students:{" "}
                  {detail.output_summary.eligible_students} • Notifications:{" "}
                  {detail.output_summary.notifications_sent}
                </p>
              </div>
            )}
          </section>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
              <h3 className="text-sm font-semibold text-white">Generated Task Plan</h3>
              <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                {detail.tasks.map((t) => (
                  <div
                    key={t.id}
                    className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs flex items-start justify-between gap-3"
                  >
                    <div>
                      <p className="font-semibold text-white">
                        Step {t.step_number}: <span className="font-mono text-blue-300">{t.task_name}</span>
                      </p>
                      <p className="text-slate-400 mt-0.5">
                        {t.input_data?.justification || "Planned step"}
                      </p>
                      {t.error_message && (
                        <p className="text-rose-300 mt-1">{t.error_message}</p>
                      )}
                    </div>
                    <span className="shrink-0 px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase text-[10px]">
                      {t.status}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Tool Execution Traces & Sanitized Outputs
              </h3>
              <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                {detail.tool_logs.length === 0 ? (
                  <p className="text-xs text-slate-500">No tool calls recorded yet.</p>
                ) : (
                  detail.tool_logs.map((log) => (
                    <div
                      key={log.id}
                      className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-blue-300">
                          {log.tool_name}
                        </span>
                        <span className="text-slate-400 flex items-center gap-2">
                          <Clock className="h-3 w-3" />
                          {log.duration_ms ?? 0} ms • retries: {log.retry_count} •{" "}
                          <span
                            className={
                              log.status === "success"
                                ? "text-emerald-300"
                                : log.status === "rejected"
                                ? "text-rose-300"
                                : "text-amber-300"
                            }
                          >
                            {log.status}
                          </span>
                        </span>
                      </div>
                      {log.justification && (
                        <p className="text-slate-300">Decision: {log.justification}</p>
                      )}
                      {log.response_payload && (
                        <pre className="text-[11px] text-slate-400 bg-slate-900 p-2 rounded overflow-x-auto">
                          {JSON.stringify(log.response_payload, null, 2)}
                        </pre>
                      )}
                    </div>
                  ))
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
