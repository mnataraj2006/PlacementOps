import { useEffect, useState } from "react";
import { Briefcase, Save } from "lucide-react";
import { listDrives, updateDriveRequirements } from "../lib/api";

export function DriveDetailsPage() {
  const [drives, setDrives] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [minCgpa, setMinCgpa] = useState("");
  const [maxBacklogs, setMaxBacklogs] = useState("");
  const [depts, setDepts] = useState("");
  const [skills, setSkills] = useState("");
  const [allowPlaced, setAllowPlaced] = useState(false);
  const [statusMsg, setStatusMsg] = useState(null);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    listDrives()
      .then((data) => {
        setDrives(data);
        if (data.length > 0) {
          selectDrive(data[0]);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  function selectDrive(drive) {
    setSelectedId(String(drive.id));
    setMinCgpa(String(drive.min_cgpa ?? "0.00"));
    setMaxBacklogs(String(drive.max_backlogs ?? 0));
    setDepts((drive.allowed_departments || []).join(", "));
    setSkills((drive.required_skills || []).join(", "));
    setAllowPlaced(Boolean(drive.allow_already_placed));
    setStatusMsg(null);
  }

  async function handleSave(e) {
    e.preventDefault();
    if (!selectedId) return;
    setSaving(true);
    setError(null);
    setStatusMsg(null);
    try {
      const updated = await updateDriveRequirements(selectedId, {
        min_cgpa: minCgpa,
        max_backlogs: Number(maxBacklogs),
        allow_already_placed: allowPlaced,
        allowed_departments: depts.split(",").map((s) => s.trim()).filter(Boolean),
        required_skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
        auto_reevaluate: true,
      });
      setStatusMsg(
        `Updated to v${updated.requirement_version} and re-evaluated: ${updated.eligible_count} eligible, ${updated.not_eligible_count} excluded, ${updated.needs_review_count} needs review.`
      );
      const refreshed = await listDrives();
      setDrives(refreshed);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const currentDrive = drives.find((d) => String(d.id) === selectedId);

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Briefcase className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">Recruitment Drive Details</h2>
              <p className="text-xs text-slate-400">
                Inspect and update drive criteria with automatic requirement version tracking & re-evaluation.
              </p>
            </div>
          </div>
          <select
            value={selectedId}
            onChange={(e) => {
              const found = drives.find((d) => String(d.id) === e.target.value);
              if (found) selectDrive(found);
            }}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          >
            {drives.length === 0 ? (
              <option value="">No recruitment drives yet</option>
            ) : (
              drives.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} ({d.drive_code} • v{d.requirement_version})
                </option>
              ))
            )}
          </select>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            {statusMsg}
          </div>
        )}

        {currentDrive ? (
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Minimum CGPA</label>
                <input
                  type="number"
                  step="0.01"
                  value={minCgpa}
                  onChange={(e) => setMinCgpa(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Max Active Backlogs</label>
                <input
                  type="number"
                  value={maxBacklogs}
                  onChange={(e) => setMaxBacklogs(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Allowed Departments (comma-separated)</label>
                <input
                  type="text"
                  value={depts}
                  onChange={(e) => setDepts(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Mandatory Skills (comma-separated)</label>
                <input
                  type="text"
                  value={skills}
                  onChange={(e) => setSkills(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
            </div>

            <label className="inline-flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={allowPlaced}
                onChange={(e) => setAllowPlaced(e.target.checked)}
              />
              Allow already placed students
            </label>

            <div>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? "Saving & Re-evaluating..." : "Save Requirements & Bump Version"}
              </button>
            </div>
          </form>
        ) : (
          <p className="text-xs text-slate-500">
            Ingest a document and run the agent to create your first recruitment drive.
          </p>
        )}
      </section>
    </div>
  );
}
