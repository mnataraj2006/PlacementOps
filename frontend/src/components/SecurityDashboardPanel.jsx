import { useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { fetchSecurityEvents, verifyAuditChainApi } from "../lib/api";

export function SecurityDashboardPanel() {
  const [token, setToken] = useState("");
  const [events, setEvents] = useState(null);
  const [chainStatus, setChainStatus] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function loadSecurityData() {
    setLoading(true);
    setError(null);
    try {
      const [ev, ch] = await Promise.all([
        fetchSecurityEvents(token.trim()),
        verifyAuditChainApi(token.trim()),
      ]);
      setEvents(ev);
      setChainStatus(ch);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Security Event Dashboard & Tamper-Evident Audit
            </h2>
            <p className="text-sm text-slate-400">
              Inspect blocked tool calls, policy violations, and SHA-256 audit chain integrity.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Officer / Auditor JWT"
              className="w-60 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
            />
            <button
              type="button"
              onClick={loadSecurityData}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Load Security Events
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {chainStatus && (
          <div
            className={`rounded-lg border p-4 text-xs flex items-center justify-between ${
              chainStatus.chain_valid
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                : "border-rose-500/30 bg-rose-500/10 text-rose-200"
            }`}
          >
            <span className="inline-flex items-center gap-2 font-medium">
              {chainStatus.chain_valid ? (
                <ShieldCheck className="h-4 w-4" />
              ) : (
                <ShieldAlert className="h-4 w-4" />
              )}
              Audit Hash Chain: {chainStatus.chain_valid ? "VERIFIED INTACT" : "TAMPERING DETECTED"}
            </span>
            <span>Chained Records: {chainStatus.total_chained_records}</span>
          </div>
        )}

        {events && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-2">
              <h3 className="text-xs font-semibold text-rose-300 uppercase">
                Blocked Tool Calls ({events.blocked_tool_calls.length})
              </h3>
              {events.blocked_tool_calls.length === 0 ? (
                <p className="text-xs text-slate-500">No blocked tool calls recorded.</p>
              ) : (
                events.blocked_tool_calls.map((b) => (
                  <div key={b.id} className="text-xs border-b border-slate-800 pb-2">
                    <p className="font-semibold text-white">{b.tool_name}</p>
                    <p className="text-rose-200">{b.error_message}</p>
                  </div>
                ))
              )}
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-2">
              <h3 className="text-xs font-semibold text-indigo-300 uppercase">
                Security & Approval Audit Events ({events.audit_events.length})
              </h3>
              {events.audit_events.length === 0 ? (
                <p className="text-xs text-slate-500">No audit events recorded.</p>
              ) : (
                events.audit_events.map((a) => (
                  <div key={a.id} className="text-xs border-b border-slate-800 pb-2">
                    <p className="font-semibold text-white">
                      {a.action} ({a.entity_type})
                    </p>
                    <p className="text-slate-400">
                      Actor: {a.actor_type} • Hash: {a.record_hash?.slice(0, 12)}...
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
