import {
  Bot,
  CheckCircle2,
  ClipboardList,
  FileCheck2,
  FileText,
  Plug,
  Shield,
  Users,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "overview", label: "System Overview", icon: Bot, enabled: true },
  { id: "ingestion", label: "Document Ingestion", icon: FileText, enabled: true },
  { id: "eligibility", label: "Eligibility Engine", icon: Users, enabled: true },
  { id: "approvals", label: "Approval Queue", icon: CheckCircle2, enabled: true },
  { id: "integrations", label: "Integrations", icon: Plug, enabled: true },
  { id: "memory", label: "Memory & Worker", icon: ClipboardList, enabled: true },
  { id: "security", label: "Security & Audit", icon: Shield, enabled: true },
  { id: "reports", label: "Audit Reports", icon: FileCheck2, enabled: false },
];

export function Layout({ activeTab, onSelectTab, children }) {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      <aside className="w-64 border-r border-slate-800 bg-slate-900/60 hidden md:flex flex-col">
        <div className="p-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white">
              PO
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-white">
                PlacementOps
              </h1>
              <p className="text-xs text-slate-400">Autopilot Control Plane</p>
            </div>
          </div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon, enabled }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                disabled={!enabled}
                onClick={() => enabled && onSelectTab(id)}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-left transition ${
                  active
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 font-medium"
                    : enabled
                    ? "text-slate-300 hover:bg-slate-800/70"
                    : "text-slate-500 opacity-60 cursor-not-allowed"
                }`}
                title={enabled ? label : "Scheduled for upcoming phase"}
              >
                <Icon className="h-4 w-4" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>
        <div className="p-4 border-t border-slate-800 text-xs text-slate-500">
          Vlinder Hackathon • Track 1: Autopilot
        </div>
      </aside>

      <div className="flex-1 flex flex-col">
        <header className="h-14 border-b border-slate-800 bg-slate-900/40 px-6 flex items-center justify-between">
          <span className="text-sm font-medium text-slate-300">
            Autonomous Campus Recruitment Workflow Agent
          </span>
          <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
            Phase 3: Ingestion & AI Extraction
          </span>
        </header>
        <main className="flex-1 p-6 max-w-6xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
