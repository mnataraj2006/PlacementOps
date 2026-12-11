import { useCallback, useEffect, useState } from "react";
import { Check, Edit3, History, ShieldAlert, X, Ban } from "lucide-react";
import {
  decideApproval,
  listApprovalAuditHistory,
  listApprovals,
} from "../lib/api";

const STATUS_BADGE = {
  pending: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  approved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  modifications_requested: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  cancelled: "bg-slate-700/40 text-slate-300 border-slate-600",
  expired: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  invalidated: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

export function ApprovalCenterPanel() {
  const [approvals, setApprovals] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [token, setToken] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [items, logs] = await Promise.all([
        listApprovals(),
        listApprovalAuditHistory(),
      ]);
      setApprovals(items);
      setAuditLogs(logs);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function handleDecision(approvalId, decision) {
    setError(null);
    try {
      await decideApproval(
        approvalId,
        { decision, notes: notes || null, auto_resume: true },
        token.trim()
      );
      setNotes("");
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Placement Officer Approval Center
            </h2>
            <p className="text-sm text-slate-400">
              Human-in-the-loop gate bound to exact payload hash, recipients, and requirement version.
            </p>
          </div>
          <input
            type="password"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Placement Officer JWT Bearer Token"
            className="w-72 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500"
          />
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {loading && approvals.length === 0 ? (
          <p className="text-xs text-slate-400">Loading approval requests...</p>
        ) : approvals.length === 0 ? (
          <p className="text-xs text-slate-400">No approval requests recorded yet.</p>
        ) : (
          <div className="space-y-4">
            {approvals.map((a) => {
              const p = a.payload_preview || {};
              const details = p.recruitment_details || {};
              const elig = p.eligibility_summary || {};
              const isActionable = a.status === "pending" || a.status === "modifications_requested";
              return (
                <div
                  key={a.id}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-sm font-semibold text-white">
                        #{a.id} • {details.title || a.action_type}
                      </span>
                      <p className="text-xs text-slate-400">
                        Drive v{a.requirement_version} • Hash:{" "}
                        {a.payload_hash ? `${a.payload_hash.slice(0, 12)}...` : "N/A"}
                      </p>
                    </div>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs border font-medium ${
                        STATUS_BADGE[a.status] || "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {a.status}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div className="rounded-md border border-slate-800 bg-slate-900/60 p-3 space-y-1">
                      <p className="text-slate-400 font-medium">Proposed Actions & Destination</p>
                      <p className="text-slate-200">
                        {(p.proposed_actions || []).join(", ") || a.action_type}
                      </p>
                      <p className="text-slate-400">Destination: {p.destination || "External"}</p>
                      <p className="text-slate-400">
                        Eligible: {elig.eligible_count ?? 0} • Excluded: {elig.not_eligible_count ?? 0} • Review:{" "}
                        {elig.needs_review_count ?? 0}
                      </p>
                    </div>
                    <div className="rounded-md border border-slate-800 bg-slate-900/60 p-3 space-y-1">
                      <p className="text-slate-400 font-medium">Reason & Recipients</p>
                      <p className="text-amber-200 flex items-start gap-1.5">
                        <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                        {p.reason_approval_required || "Approval required before external action."}
                      </p>
                      <p className="text-slate-300">
                        Recipients: {(p.recipient_list || []).join(", ") || "Dry-run test mode"}
                      </p>
                    </div>
                  </div>

                  {isActionable && (
                    <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800">
                      <input
                        type="text"
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        placeholder="Reviewer notes (optional)"
                        className="flex-1 min-w-[200px] rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100"
                      />
                      <button
                        type="button"
                        onClick={() => handleDecision(a.id, "approved")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
                      >
                        <Check className="h-3.5 w-3.5" /> Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDecision(a.id, "modifications_requested")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white"
                      >
                        <Edit3 className="h-3.5 w-3.5" /> Request Modifications
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDecision(a.id, "rejected")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-rose-600 hover:bg-rose-500 text-white"
                      >
                        <X className="h-3.5 w-3.5" /> Reject
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDecision(a.id, "cancelled")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-200"
                      >
                        <Ban className="h-3.5 w-3.5" /> Cancel
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="flex items-center gap-2 text-sm font-semibold text-white mb-3">
          <History className="h-4 w-4 text-indigo-400" />
          Approval Audit History
        </div>
        {auditLogs.length === 0 ? (
          <p className="text-xs text-slate-500">No approval audit events recorded yet.</p>
        ) : (
          <div className="space-y-2">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                className="text-xs rounded-md border border-slate-800 bg-slate-950/60 px-3 py-2 flex items-center justify-between gap-2"
              >
                <span className="text-slate-200">
                  <span className="font-semibold text-indigo-300">{log.action}</span> on Approval #
                  {log.entity_id} by {log.actor_type}
                </span>
                <span className="text-slate-500">{log.created_at}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
