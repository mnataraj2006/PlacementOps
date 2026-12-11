import { useEffect, useState } from "react";
import { Bot, Inbox, RefreshCw } from "lucide-react";
import { ExtractionReviewCard } from "../components/ExtractionReviewCard";
import { listIngestedDocuments, startAgentRun } from "../lib/api";

export function RecruitmentInboxPage({ onRunStarted }) {
  const [docs, setDocs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);

  function loadDocs() {
    setLoading(true);
    setError(null);
    listIngestedDocuments(50)
      .then((res) => {
        setDocs(res.items || []);
        if (res.items?.length && !selected) {
          setSelected(res.items[0]);
        }
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    loadDocs();
  }, []);

  async function handleLaunchAgent(doc) {
    setStarting(true);
    setError(null);
    try {
      const company = doc.extracted_data?.company_name || "Recruitment Drive";
      const run = await startAgentRun({
        goal: `Process recruitment drive for ${company}`,
        document_id: doc.id,
        max_steps: 20,
      });
      onRunStarted(run.run_uuid);
    } catch (err) {
      setError(err.message);
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Inbox className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">Recruitment Inbox</h2>
              <p className="text-xs text-slate-400">
                Ingested emails and PDF notices ready for review or autonomous agent execution.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadDocs}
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

        {loading && docs.length === 0 ? (
          <p className="text-xs text-slate-400">Loading inbox...</p>
        ) : docs.length === 0 ? (
          <p className="text-xs text-slate-500">
            No ingested documents yet. Use Upload & AI Review to ingest a recruitment email or PDF.
          </p>
        ) : (
          <div className="space-y-2">
            {docs.map((d) => (
              <div
                key={d.id}
                onClick={() => setSelected(d)}
                className={`rounded-lg border p-3.5 text-xs flex flex-wrap items-center justify-between gap-3 cursor-pointer transition ${
                  selected?.id === d.id
                    ? "border-blue-500/50 bg-blue-500/10"
                    : "border-slate-800 bg-slate-950/60 hover:bg-slate-900"
                }`}
              >
                <div>
                  <p className="font-semibold text-white">
                    {d.extracted_data?.company_name || "Unidentified Company"} —{" "}
                    {d.extracted_data?.job_role || "Role N/A"}
                  </p>
                  <p className="text-slate-400 mt-0.5">
                    {d.source_type.toUpperCase()} • {d.source_subject || d.source_filename || d.document_uuid.slice(0, 8)} • Status:{" "}
                    {d.status}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={starting}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleLaunchAgent(d);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50"
                >
                  <Bot className="h-3.5 w-3.5" />
                  Start Agent Run
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {selected && <ExtractionReviewCard doc={selected} />}
    </div>
  );
}
