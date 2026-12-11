import { AlertTriangle, CheckCircle2, FileSearch, HelpCircle, ShieldCheck } from "lucide-react";

function TagList({ items, tone = "slate", emptyText = "None" }) {
  if (!items || items.length === 0) {
    return <span className="text-xs text-slate-500">{emptyText}</span>;
  }
  const tones = {
    slate: "bg-slate-800 text-slate-200 border-slate-700",
    indigo: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
    amber: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    rose: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    emerald: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  };
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((item, idx) => (
        <span
          key={`${item}-${idx}`}
          className={`px-2 py-0.5 rounded-md text-xs border ${tones[tone]}`}
        >
          {String(item)}
        </span>
      ))}
    </div>
  );
}

export function ExtractionReviewCard({ doc }) {
  if (!doc) return null;
  const d = doc.extracted_data || {};

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-lg font-semibold text-white">
              {d.company_name || "Unidentified Company"} — {d.job_role || "Role Not Specified"}
            </h3>
            {doc.is_duplicate && (
              <span className="px-2 py-0.5 text-xs rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                Duplicate Detected (Cached)
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Source: <span className="uppercase">{doc.source_type}</span>
            {doc.source_filename ? ` • ${doc.source_filename}` : ""}
            {doc.source_subject ? ` • ${doc.source_subject}` : ""}
            {` • Pages: ${doc.page_count} • Hash: ${doc.content_hash.slice(0, 12)}...`}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {doc.clarification_required ? (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30">
              <AlertTriangle className="h-3.5 w-3.5" />
              Clarification Required
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Ready for Planning
            </span>
          )}
        </div>
      </div>

      {doc.clarification_required && doc.clarification_questions?.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4">
          <div className="flex items-center gap-2 text-amber-300 text-sm font-medium mb-2">
            <HelpCircle className="h-4 w-4" />
            Clarification Requests (No Guessing Applied)
          </div>
          <ul className="list-disc list-inside space-y-1 text-xs text-amber-100">
            {doc.clarification_questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <p className="text-xs text-slate-400">Min CGPA</p>
          <p className="font-semibold text-white mt-0.5">
            {d.min_cgpa !== null && d.min_cgpa !== undefined ? d.min_cgpa : "Missing"}
          </p>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <p className="text-xs text-slate-400">Allowed Backlogs</p>
          <p className="font-semibold text-white mt-0.5">
            {d.allowed_active_backlogs !== null && d.allowed_active_backlogs !== undefined
              ? d.allowed_active_backlogs
              : "Missing"}
          </p>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <p className="text-xs text-slate-400">Salary / CTC</p>
          <p className="font-semibold text-white mt-0.5">
            {d.annual_salary_or_range || "Not Specified"}
          </p>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <p className="text-xs text-slate-400">Deadline (UTC)</p>
          <p className="font-semibold text-white mt-0.5 text-xs">
            {d.registration_deadline || "Missing"}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="space-y-2">
          <p className="text-xs font-medium text-slate-300">Eligible Departments</p>
          <TagList items={d.eligible_departments} tone="indigo" emptyText="Not specified" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-slate-300">Graduation Batch</p>
          <TagList items={d.graduation_batch} tone="indigo" emptyText="Not specified" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-slate-300">Required Skills</p>
          <TagList items={d.required_skills} tone="emerald" emptyText="None listed" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-slate-300">Recruitment Rounds</p>
          <TagList items={d.recruitment_rounds} tone="slate" emptyText="None listed" />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-800">
        <div className="space-y-2">
          <p className="text-xs font-medium text-emerald-300">Explicit Requirements</p>
          <TagList items={d.explicit_requirements} tone="emerald" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-indigo-300">Optional Preferences</p>
          <TagList items={d.optional_preferences} tone="indigo" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-rose-300">Missing Information</p>
          <TagList items={d.missing_information} tone="rose" />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-amber-300">Ambiguous Conditions</p>
          <TagList items={d.ambiguous_conditions} tone="amber" />
        </div>
      </div>

      {doc.evidence?.length > 0 && (
        <div className="pt-2 border-t border-slate-800">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-300 mb-2">
            <FileSearch className="h-4 w-4 text-indigo-400" />
            Source Evidence
          </div>
          <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
            {doc.evidence.map((ev, idx) => (
              <div
                key={idx}
                className="text-xs rounded-md border border-slate-800 bg-slate-950/60 px-3 py-2 flex items-start justify-between gap-3"
              >
                <div>
                  <span className="font-semibold text-indigo-300">{ev.field_name}: </span>
                  <span className="text-slate-300">&ldquo;{ev.excerpt}&rdquo;</span>
                </div>
                {ev.page_number && (
                  <span className="shrink-0 text-slate-500">p.{ev.page_number}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {doc.llm_metrics && (
        <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
            Provider: {doc.llm_metrics.provider} ({doc.llm_metrics.model})
          </span>
          <span>
            Tokens: {doc.llm_metrics.total_tokens} (prompt {doc.llm_metrics.prompt_tokens} / out{" "}
            {doc.llm_metrics.candidates_tokens}) • Latency: {doc.llm_metrics.latency_ms} ms
          </span>
        </div>
      )}
    </section>
  );
}
