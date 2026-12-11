import { useEffect, useState } from "react";
import { Download, Play, RefreshCw } from "lucide-react";
import {
  downloadEligibilityCsv,
  evaluateDrive,
  getDriveEligibilityResults,
  listDrives,
} from "../lib/api";

const DECISION_STYLES = {
  ELIGIBLE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  NOT_ELIGIBLE: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  NEEDS_REVIEW: "bg-amber-500/15 text-amber-300 border-amber-500/30",
};

export function EligibilityPanel() {
  const [drives, setDrives] = useState([]);
  const [selectedDriveId, setSelectedDriveId] = useState("");
  const [decisionFilter, setDecisionFilter] = useState("");
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    listDrives()
      .then((data) => {
        setDrives(data);
        if (data.length > 0) {
          setSelectedDriveId(String(data[0].id));
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!selectedDriveId) return;
    setLoading(true);
    setError(null);
    getDriveEligibilityResults(selectedDriveId, decisionFilter)
      .then(setSummary)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [selectedDriveId, decisionFilter]);

  async function handleEvaluate() {
    if (!selectedDriveId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await evaluateDrive(selectedDriveId, false);
      setSummary(res);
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
              Deterministic Student Eligibility Engine
            </h2>
            <p className="text-sm text-slate-400">
              Rule-by-rule evaluation with requirement versioning, manual review flagging, and CSV export.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedDriveId}
              onChange={(e) => setSelectedDriveId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            >
              {drives.length === 0 ? (
                <option value="">No drives available</option>
              ) : (
                drives.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title} (v{d.requirement_version})
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              disabled={!selectedDriveId || loading}
              onClick={handleEvaluate}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50"
            >
              {loading ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Evaluate / Re-evaluate
            </button>
            {selectedDriveId && (
              <button
                type="button"
                onClick={() => downloadEligibilityCsv(selectedDriveId).catch((e) => setError(e.message))}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {summary && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">Eligible</p>
                <p className="text-xl font-semibold text-emerald-300">{summary.eligible_count}</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">Not Eligible</p>
                <p className="text-xl font-semibold text-rose-300">{summary.not_eligible_count}</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">Needs Review</p>
                <p className="text-xl font-semibold text-amber-300">{summary.needs_review_count}</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">Requirement Version</p>
                <p className="text-xl font-semibold text-indigo-300">v{summary.requirement_version}</p>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {["", "ELIGIBLE", "NOT_ELIGIBLE", "NEEDS_REVIEW"].map((f) => (
                <button
                  key={f || "ALL"}
                  type="button"
                  onClick={() => setDecisionFilter(f)}
                  className={`px-3 py-1.5 rounded-lg text-xs border ${
                    decisionFilter === f
                      ? "bg-indigo-600 text-white border-indigo-500"
                      : "bg-slate-800 text-slate-300 border-slate-700"
                  }`}
                >
                  {f || "ALL"}
                </button>
              ))}
            </div>

            <div className="overflow-x-auto border border-slate-800 rounded-lg">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-3 py-2.5">Reg No</th>
                    <th className="px-3 py-2.5">Student</th>
                    <th className="px-3 py-2.5">Dept / Batch</th>
                    <th className="px-3 py-2.5">CGPA / Backlogs</th>
                    <th className="px-3 py-2.5">Decision</th>
                    <th className="px-3 py-2.5">Reasons</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {summary.items.map((item) => (
                    <tr key={item.student_id} className="hover:bg-slate-900/40">
                      <td className="px-3 py-2.5 font-mono text-slate-300">
                        {item.registration_number}
                      </td>
                      <td className="px-3 py-2.5 text-white font-medium">{item.full_name}</td>
                      <td className="px-3 py-2.5 text-slate-300">
                        {item.department} • {item.graduation_year}
                      </td>
                      <td className="px-3 py-2.5 text-slate-300">
                        {item.cgpa} • {item.active_backlogs} BL
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full border text-[11px] font-medium ${
                            DECISION_STYLES[item.decision] || ""
                          }`}
                        >
                          {item.decision}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 text-slate-400">
                        {item.reasons.join("; ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
