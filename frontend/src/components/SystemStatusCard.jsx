import { Activity, Database, RefreshCw, Cpu, Clock } from "lucide-react";

function StatusBadge({ ok, trueText = "Connected", falseText = "Disconnected" }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        ok
          ? "bg-emerald-500/10 text-emerald-300 border-emerald-500/30"
          : "bg-amber-500/10 text-amber-300 border-amber-500/30"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-400" : "bg-amber-400"}`}
      />
      {ok ? trueText : falseText}
    </span>
  );
}

export function SystemStatusCard({ health, loading, error, onRefresh }) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
        <div className="min-w-0">
          <h2 className="text-lg font-semibold text-white">System Health & Readiness</h2>
          <p className="text-sm text-slate-400">
            Live connectivity check against FastAPI backend, MySQL, APScheduler, and LLM provider.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="shrink-0 inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error ? (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          Unable to reach backend health endpoint: {error}
        </div>
      ) : !health ? (
        <div className="text-sm text-slate-400">Checking backend services...</div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-slate-400 flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5 text-indigo-400" />
                Backend API
              </span>
              <StatusBadge
                ok={health.status === "healthy"}
                trueText="Healthy"
                falseText="Degraded"
              />
            </div>
            <p className="text-sm font-medium text-white">
              {health.app_name} v{health.version}
            </p>
            <p className="text-xs text-slate-500 mt-0.5">Env: {health.environment}</p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-slate-400 flex items-center gap-1.5">
                <Database className="h-3.5 w-3.5 text-indigo-400" />
                MySQL Database
              </span>
              <StatusBadge ok={health.database === "connected"} />
            </div>
            <p className="text-sm font-medium text-white">
              {health.database === "connected" ? "Ready" : "Not Connected"}
            </p>
            <p className="text-xs text-slate-500 mt-0.5">
              {health.database_error || "SQLAlchemy + PyMySQL"}
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-slate-400 flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-indigo-400" />
                APScheduler
              </span>
              <StatusBadge
                ok={health.scheduler_running}
                trueText="Running"
                falseText="Stopped"
              />
            </div>
            <p className="text-sm font-medium text-white">Background Monitor</p>
            <p className="text-xs text-slate-500 mt-0.5">Deadline & job runner</p>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-slate-400 flex items-center gap-1.5">
                <Cpu className="h-3.5 w-3.5 text-indigo-400" />
                LLM Provider
              </span>
              <StatusBadge
                ok={health.llm_configured}
                trueText="Configured"
                falseText="Key Missing"
              />
            </div>
            <p className="text-sm font-medium text-white uppercase">
              {health.llm_provider}
            </p>
            <p className="text-xs text-slate-500 mt-0.5">Replaceable provider interface</p>
          </div>
        </div>
      )}
    </section>
  );
}
