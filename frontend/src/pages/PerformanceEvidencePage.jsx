import { useEffect, useState } from "react";
import { BarChart3, RefreshCw, ShieldCheck } from "lucide-react";
import {
  fetchBenchmarkResults,
  fetchStudentStats,
  listAgentRuns,
  listIngestedDocuments,
  verifyAuditChainApi,
} from "../lib/api";

export function PerformanceEvidencePage() {
  const [runs, setRuns] = useState([]);
  const [docs, setDocs] = useState([]);
  const [studentStats, setStudentStats] = useState(null);
  const [auditChain, setAuditChain] = useState(null);
  const [benchmark, setBenchmark] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [r, d, st, au, bm] = await Promise.all([
        listAgentRuns(100),
        listIngestedDocuments(50),
        fetchStudentStats(),
        verifyAuditChainApi().catch(() => null),
        fetchBenchmarkResults().catch(() => null),
      ]);
      setRuns(r);
      setDocs(d.items || []);
      setStudentStats(st);
      setAuditChain(au);
      setBenchmark(bm);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  const totalTokens = docs.reduce((acc, d) => acc + (d.llm_metrics?.total_tokens || 0), 0);
  const avgLatencyMs =
    docs.length > 0
      ? Math.round(docs.reduce((acc, d) => acc + (d.llm_metrics?.latency_ms || 0), 0) / docs.length)
      : 0;
  const completedRuns = runs.filter((r) => r.status === "COMPLETED").length;
  const failedRuns = runs.filter((r) => r.status === "FAILED").length;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-5">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">
                Performance & Auditable Execution Evidence
              </h2>
              <p className="text-xs text-slate-400">
                100% live backend telemetry from agent runs, LLM extraction metrics, and audit integrity checks.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <p className="text-slate-400">Completed Agent Runs</p>
            <p className="text-2xl font-semibold text-emerald-300 mt-1">{completedRuns}</p>
            <p className="text-slate-500 mt-1">Total: {runs.length} • Failed: {failedRuns}</p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <p className="text-slate-400">LLM Tokens Consumed</p>
            <p className="text-2xl font-semibold text-blue-300 mt-1">{totalTokens}</p>
            <p className="text-slate-500 mt-1">
              Across {docs.length} ingested docs • Avg {avgLatencyMs} ms
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <p className="text-slate-400">Audit Hash Chain</p>
            <p className="text-2xl font-semibold text-white mt-1 flex items-center gap-1.5">
              <ShieldCheck className="h-5 w-5 text-emerald-400" />
              {auditChain ? (auditChain.chain_valid ? "VALID" : "BROKEN") : "N/A"}
            </p>
            <p className="text-slate-500 mt-1">
              {auditChain ? `${auditChain.total_chained_records} chained records` : "Requires Officer/Auditor"}
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <p className="text-slate-400">Department Coverage</p>
            <p className="text-2xl font-semibold text-white mt-1">
              {studentStats ? studentStats.by_department.length : 0} depts
            </p>
            <p className="text-slate-500 mt-1">
              {studentStats ? `${studentStats.total_students} synthetic students` : "No data"}
            </p>
          </div>
        </div>

        {studentStats?.by_department?.length > 0 && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-2">
            <h3 className="text-xs font-semibold text-slate-300 uppercase">
              Real Department Breakdown
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-2 text-xs">
              {studentStats.by_department.map((d) => (
                <div key={d.department} className="rounded border border-slate-800 bg-slate-900 p-2.5">
                  <p className="font-semibold text-white">{d.department}</p>
                  <p className="text-slate-400">{d.count} students</p>
                  <p className="text-blue-300">Avg CGPA: {d.avg_cgpa}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {benchmark?.available && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold text-blue-300 uppercase">
                Measured 10-Scenario Benchmark Evidence ({benchmark.llm_mode})
              </h3>
              <span className="text-[11px] text-slate-400">
                Manual Steps Eliminated / Drive: {benchmark.metrics?.manual_steps_eliminated_per_completed_drive}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div className="rounded border border-slate-800 bg-slate-900 p-2.5">
                <p className="text-slate-400">Extraction Accuracy</p>
                <p className="font-semibold text-emerald-300">{benchmark.metrics?.extraction_field_accuracy_pct}%</p>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-2.5">
                <p className="text-slate-400">Eligibility Accuracy</p>
                <p className="font-semibold text-emerald-300">{benchmark.metrics?.eligibility_decision_accuracy_pct}%</p>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-2.5">
                <p className="text-slate-400">Completion Rate</p>
                <p className="font-semibold text-blue-300">{benchmark.metrics?.end_to_end_completion_rate_pct}%</p>
              </div>
              <div className="rounded border border-slate-800 bg-slate-900 p-2.5">
                <p className="text-slate-400">Avg Auto Duration</p>
                <p className="font-semibold text-white">{benchmark.metrics?.avg_automated_execution_ms} ms</p>
              </div>
            </div>
            <p className="text-[11px] text-slate-500">
              {benchmark.metrics?.manual_baseline_duration_note}
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
