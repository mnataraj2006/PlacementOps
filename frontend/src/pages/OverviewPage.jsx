import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Bot, CheckCircle2, RefreshCw, Users } from "lucide-react";
import { SystemStatusCard } from "../components/SystemStatusCard";
import {
  fetchHealthStatus,
  fetchStudentStats,
  listAgentRuns,
  listApprovals,
} from "../lib/api";

export function OverviewPage({ onNavigate }) {
  const [health, setHealth] = useState(null);
  const [studentStats, setStudentStats] = useState(null);
  const [runs, setRuns] = useState([]);
  const [pendingApprovals, setPendingApprovals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, st, r, app] = await Promise.all([
        fetchHealthStatus(),
        fetchStudentStats().catch(() => null),
        listAgentRuns(10).catch(() => []),
        listApprovals("pending").catch(() => []),
      ]);
      setHealth(h);
      setStudentStats(st);
      setRuns(r);
      setPendingApprovals(app);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-white">Operations Overview</h2>
          <p className="text-sm text-slate-400">
            Live metrics from FastAPI, MySQL, student records, and autonomous agent runs.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh All
        </button>
      </div>

      <SystemStatusCard health={health} loading={loading} error={error} onRefresh={loadAll} />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
            <span>Synthetic Student Pool</span>
            <Users className="h-4 w-4 text-blue-400" />
          </div>
          <p className="text-2xl font-semibold text-white">
            {studentStats ? studentStats.total_students : "—"}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {studentStats
              ? `${studentStats.unplaced_students} unplaced • Avg CGPA ${studentStats.average_cgpa}`
              : "No student metrics available"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
            <span>Recent Agent Runs</span>
            <Bot className="h-4 w-4 text-blue-400" />
          </div>
          <p className="text-2xl font-semibold text-white">{runs.length}</p>
          <p className="text-xs text-slate-400 mt-1">
            {runs.filter((r) => r.status === "COMPLETED").length} completed •{" "}
            {runs.filter((r) => r.status === "WAITING_FOR_APPROVAL").length} awaiting approval
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
            <span>Pending Approvals</span>
            <CheckCircle2 className="h-4 w-4 text-amber-400" />
          </div>
          <p className="text-2xl font-semibold text-amber-300">{pendingApprovals.length}</p>
          <button
            type="button"
            onClick={() => onNavigate("approvals")}
            className="text-xs text-blue-400 hover:text-blue-300 inline-flex items-center gap-1 mt-1"
          >
            Open Approval Center <ArrowRight className="h-3 w-3" />
          </button>
        </div>
      </div>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-sm font-semibold text-white mb-3">Quick Workflow Launch</h3>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => onNavigate("ingestion")}
            className="px-4 py-2 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white"
          >
            1. Upload / Paste Recruitment Document
          </button>
          <button
            type="button"
            onClick={() => onNavigate("agent")}
            className="px-4 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
          >
            2. Open Agent Execution Monitor
          </button>
          <button
            type="button"
            onClick={() => onNavigate("eligibility")}
            className="px-4 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
          >
            3. Review Eligibility Results
          </button>
        </div>
      </section>
    </div>
  );
}
