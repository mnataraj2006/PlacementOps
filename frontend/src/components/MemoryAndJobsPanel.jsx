import { useCallback, useEffect, useState } from "react";
import { Brain, Clock, Play, Trash2 } from "lucide-react";
import {
  deleteMemory,
  listMemories,
  listWorkerJobs,
  triggerWorkerTick,
  upsertMemory,
} from "../lib/api";

export function MemoryAndJobsPanel() {
  const [token, setToken] = useState("");
  const [memories, setMemories] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [memKey, setMemKey] = useState("default_email_template");
  const [memType, setMemType] = useState("notification_template");
  const [memJson, setMemJson] = useState(
    '{\n  "subject_prefix": "[Campus Placement]",\n  "footer": "Placement Cell • Synthetic Demo"\n}'
  );
  const [error, setError] = useState(null);
  const [tickResult, setTickResult] = useState(null);

  const loadJobs = useCallback(async () => {
    try {
      setJobs(await listWorkerJobs());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadMemories = useCallback(async () => {
    if (!token.trim()) return;
    setError(null);
    try {
      setMemories(await listMemories(token.trim()));
    } catch (err) {
      setError(err.message);
    }
  }, [token]);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  async function handleSaveMemory(e) {
    e.preventDefault();
    setError(null);
    try {
      const parsed = JSON.parse(memJson);
      await upsertMemory(
        memKey.trim(),
        { memory_type: memType, content: parsed },
        token.trim()
      );
      await loadMemories();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(key) {
    setError(null);
    try {
      await deleteMemory(key, token.trim());
      await loadMemories();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleTick() {
    setError(null);
    try {
      const res = await triggerWorkerTick();
      setTickResult(res);
      await loadJobs();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Brain className="h-5 w-5 text-indigo-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">
                Scoped Long-Term Agent Memory
              </h2>
              <p className="text-xs text-slate-400">
                Inspect, edit, and delete saved preferences (no credentials or PII permitted).
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Officer / Coordinator JWT"
              className="w-60 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
            />
            <button
              type="button"
              onClick={loadMemories}
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
            >
              Load Preferences
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSaveMemory} className="space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <input
              type="text"
              value={memKey}
              onChange={(e) => setMemKey(e.target.value)}
              placeholder="Memory Key"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <select
              value={memType}
              onChange={(e) => setMemType(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value="notification_template">notification_template</option>
              <option value="notification_preference">notification_preference</option>
              <option value="department_alias">department_alias</option>
              <option value="workflow_settings">workflow_settings</option>
              <option value="workflow_outcome">workflow_outcome</option>
            </select>
          </div>
          <textarea
            rows={3}
            value={memJson}
            onChange={(e) => setMemJson(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-slate-100"
          />
          <button
            type="submit"
            className="px-3.5 py-2 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white"
          >
            Save Preference
          </button>
        </form>

        {memories.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-slate-800">
            {memories.map((m) => (
              <div
                key={m.id}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
              >
                <div>
                  <span className="font-semibold text-indigo-300">{m.memory_key}</span>{" "}
                  <span className="text-slate-500">({m.memory_type})</span>
                  <pre className="text-slate-300 mt-1 whitespace-pre-wrap">
                    {JSON.stringify(m.content, null, 2)}
                  </pre>
                </div>
                <button
                  type="button"
                  onClick={() => handleDelete(m.memory_key)}
                  className="text-rose-400 hover:text-rose-300 p-1"
                  title="Delete memory"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Clock className="h-5 w-5 text-indigo-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">
                Durable Background Jobs (UTC Stored • Asia/Kolkata Display)
              </h2>
              <p className="text-xs text-slate-400">
                Independent worker jobs continue running even when the frontend is closed.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleTick}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white"
          >
            <Play className="h-3.5 w-3.5" /> Run Worker Tick
          </button>
        </div>

        {tickResult && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200 font-mono">
            {JSON.stringify(tickResult)}
          </div>
        )}

        {jobs.length === 0 ? (
          <p className="text-xs text-slate-500">No background jobs scheduled yet.</p>
        ) : (
          <div className="space-y-2">
            {jobs.map((j) => (
              <div
                key={j.id}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <span className="font-semibold text-white">{j.job_key}</span>{" "}
                  <span className="text-slate-400">({j.job_type})</span>
                  <p className="text-slate-500 mt-0.5">
                    Next Run (IST): {j.next_run_at_ist || "Immediate"} • Retries: {j.retry_count}
                  </p>
                </div>
                <span className="px-2 py-0.5 rounded-full bg-slate-800 text-slate-200 border border-slate-700">
                  {j.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
