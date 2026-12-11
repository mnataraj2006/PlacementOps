import { useState } from "react";
import { Bot, Mail, Upload, Inbox, Loader2 } from "lucide-react";
import {
  ingestFromGmail,
  ingestPastedEmail,
  ingestPdfDocument,
  startAgentRun,
} from "../lib/api";
import { ExtractionReviewCard } from "./ExtractionReviewCard";

export function DocumentIngestionPanel({ onRunStarted }) {
  const [mode, setMode] = useState("paste");
  const [subject, setSubject] = useState("");
  const [sender, setSender] = useState("");
  const [body, setBody] = useState("");
  const [pdfFile, setPdfFile] = useState(null);
  const [gmailQuery, setGmailQuery] = useState("subject:campus recruitment");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      let data;
      if (mode === "paste") {
        data = await ingestPastedEmail({
          subject: subject || null,
          sender: sender || null,
          body,
        });
      } else if (mode === "pdf") {
        if (!pdfFile) {
          throw new Error("Please select a .pdf file to upload.");
        }
        data = await ingestPdfDocument(pdfFile);
      } else {
        data = await ingestFromGmail({ query: gmailQuery || null });
      }
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Extraction failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="mb-5">
          <h2 className="text-lg font-semibold text-white">
            Recruitment Document Ingestion & AI Extraction
          </h2>
          <p className="text-sm text-slate-400">
            Paste a recruitment email, upload a PDF notice (PyMuPDF), or fetch from an authorized Gmail account.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 mb-5">
          {[
            { id: "paste", label: "Paste Email", icon: Mail },
            { id: "pdf", label: "Upload PDF", icon: Upload },
            { id: "gmail", label: "Gmail Integration", icon: Inbox },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setMode(id);
                setError(null);
              }}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium border transition ${
                mode === id
                  ? "bg-indigo-600 text-white border-indigo-500"
                  : "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-700"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "paste" && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Email Subject (optional)"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                />
                <input
                  type="text"
                  value={sender}
                  onChange={(e) => setSender(e.target.value)}
                  placeholder="Sender Email (optional)"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <textarea
                rows={7}
                required
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Paste the full recruitment email text here..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
              />
            </>
          )}

          {mode === "pdf" && (
            <div className="rounded-lg border border-dashed border-slate-700 bg-slate-950/60 p-6 text-center">
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                className="text-sm text-slate-300 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-600 file:text-white hover:file:bg-indigo-500"
              />
              <p className="text-xs text-slate-500 mt-2">
                Maximum 5 MB • Validated PDF signature • Extracted per-page with PyMuPDF
              </p>
            </div>
          )}

          {mode === "gmail" && (
            <input
              type="text"
              value={gmailQuery}
              onChange={(e) => setGmailQuery(e.target.value)}
              placeholder="Gmail search query (e.g., from:hr@company.com)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
          )}

          {error && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-500 text-white transition disabled:opacity-50"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Extracting Requirements..." : "Extract & Validate"}
          </button>
        </form>
      </section>

      {result && (
        <div className="space-y-4">
          {onRunStarted && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={async () => {
                  try {
                    const company = result.extracted_data?.company_name || "Recruitment Drive";
                    const run = await startAgentRun({
                      goal: `Process recruitment drive for ${company}`,
                      document_id: result.id,
                      max_steps: 20,
                    });
                    onRunStarted(run.run_uuid);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Failed to start agent.");
                  }
                }}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
              >
                <Bot className="h-4 w-4" />
                Start Autonomous Agent Run
              </button>
            </div>
          )}
          <ExtractionReviewCard doc={result} />
        </div>
      )}
    </div>
  );
}
