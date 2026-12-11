import { useEffect, useState } from "react";
import { CheckCircle2, Plug, RefreshCw, ShieldAlert } from "lucide-react";
import { fetchIntegrationsStatus } from "../lib/api";

export function IntegrationsPanel() {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  function load() {
    setLoading(true);
    setError(null);
    fetchIntegrationsStatus()
      .then(setStatus)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-white">
              External Google Workspace Integrations
            </h2>
            <p className="text-sm text-slate-400">
              Sanitized connection status for Gmail, Google Sheets, and Google Calendar. No credentials are exposed.
            </p>
          </div>
          <button
            type="button"
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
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

        {status && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Active Mode</p>
                <p className="text-base font-semibold text-indigo-300 mt-0.5">
                  {status.integration_mode}
                </p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">Recipient Allowlist</p>
                <p className="text-base font-semibold text-white mt-0.5">
                  {status.recipient_allowlist_configured
                    ? `Configured (${status.allowlist_count} addresses)`
                    : "Not Configured"}
                </p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <p className="text-slate-400">All Adapters Ready</p>
                <p className="text-base font-semibold text-emerald-300 mt-0.5">
                  {status.live_ready ? "Ready" : "Action Required"}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {status.adapters.map((adapter) => (
                <div
                  key={adapter.adapter}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-white uppercase flex items-center gap-1.5">
                      <Plug className="h-3.5 w-3.5 text-indigo-400" />
                      {adapter.adapter.replace("_", " ")}
                    </span>
                    {adapter.configured ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                        <CheckCircle2 className="h-3 w-3" /> Ready
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-amber-500/15 text-amber-300 border border-amber-500/30">
                        <ShieldAlert className="h-3 w-3" /> Missing Config
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400">
                    OAuth Token File: {adapter.credentials_present ? "Present" : "Not Set"}
                  </p>
                  <div className="text-[11px] text-slate-500 space-y-0.5">
                    <p className="font-medium text-slate-400">Minimum OAuth Scopes:</p>
                    {adapter.required_scopes.map((sc) => (
                      <p key={sc} className="truncate font-mono">
                        {sc}
                      </p>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
