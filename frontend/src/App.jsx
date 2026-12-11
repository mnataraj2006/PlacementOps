import { useCallback, useEffect, useState } from "react";
import { ApprovalCenterPanel } from "./components/ApprovalCenterPanel";
import { DocumentIngestionPanel } from "./components/DocumentIngestionPanel";
import { EligibilityPanel } from "./components/EligibilityPanel";
import { IntegrationsPanel } from "./components/IntegrationsPanel";
import { Layout } from "./components/Layout";
import { MemoryAndJobsPanel } from "./components/MemoryAndJobsPanel";
import { SecurityDashboardPanel } from "./components/SecurityDashboardPanel";
import { SystemStatusCard } from "./components/SystemStatusCard";
import { fetchHealthStatus } from "./lib/api";

const WORKFLOW_STEPS = [
  "Receive recruitment email or document",
  "Extract structured requirements via LLM",
  "Validate extracted recruitment schema",
  "Create executable task plan",
  "Query synthetic student database",
  "Apply deterministic eligibility rules",
  "Generate personalized notifications",
  "Obtain placement officer approval",
  "Send emails to approved test recipients",
  "Update recruitment and student records",
  "Update Google Sheets tracker",
  "Create recruitment calendar event",
  "Monitor registration deadlines",
  "Generate auditable execution report",
];

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    const controller = new AbortController();
    try {
      const data = await fetchHealthStatus(controller.signal);
      setHealth(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  return (
    <Layout activeTab={activeTab} onSelectTab={setActiveTab}>
      {activeTab === "ingestion" ? (
        <DocumentIngestionPanel />
      ) : activeTab === "eligibility" ? (
        <EligibilityPanel />
      ) : activeTab === "approvals" ? (
        <ApprovalCenterPanel />
      ) : activeTab === "integrations" ? (
        <IntegrationsPanel />
      ) : activeTab === "memory" ? (
        <MemoryAndJobsPanel />
      ) : activeTab === "security" ? (
        <SecurityDashboardPanel />
      ) : (
        <div className="space-y-6">
          <SystemStatusCard
            health={health}
            loading={loading}
            error={error}
            onRefresh={loadHealth}
          />

          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
            <h2 className="text-lg font-semibold text-white mb-1">
              Autopilot 14-Step Pipeline Blueprint
            </h2>
            <p className="text-sm text-slate-400 mb-4">
              Select &ldquo;Document Ingestion&rdquo; in the sidebar to paste an email or upload a recruitment PDF.
            </p>
            <ol className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {WORKFLOW_STEPS.map((step, idx) => (
                <li
                  key={step}
                  className="flex items-center gap-3 rounded-lg border border-slate-800 bg-slate-950/50 px-3.5 py-2.5 text-sm text-slate-300"
                >
                  <span className="h-6 w-6 shrink-0 rounded-md bg-slate-800 text-slate-300 text-xs font-semibold flex items-center justify-center">
                    {idx + 1}
                  </span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </section>
        </div>
      )}
    </Layout>
  );
}
