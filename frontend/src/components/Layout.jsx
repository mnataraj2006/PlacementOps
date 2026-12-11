import { useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  Brain,
  Briefcase,
  CheckCircle2,
  Clock,
  FileText,
  Inbox,
  LogOut,
  Menu,
  Plug,
  Shield,
  Ticket,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export const NAV_GROUPS = [
  {
    title: "Operations",
    items: [
      { id: "overview", label: "Overview", icon: Activity },
      { id: "agent", label: "Agent Monitor", icon: Bot },
      { id: "approvals", label: "Approval Center", icon: CheckCircle2 },
    ],
  },
  {
    title: "Recruitment",
    items: [
      { id: "inbox", label: "Recruitment Inbox", icon: Inbox },
      { id: "ingestion", label: "Upload & AI Review", icon: FileText },
      { id: "drives", label: "Drive Details", icon: Briefcase },
      { id: "eligibility", label: "Eligibility Results", icon: Users },
      { id: "students", label: "Students", icon: Users },
      { id: "registrations", label: "Registrations", icon: Ticket },
    ],
  },
  {
    title: "Governance & System",
    items: [
      { id: "jobs", label: "Background Jobs", icon: Clock },
      { id: "integrations", label: "Integrations", icon: Plug },
      { id: "memory", label: "Agent Memory", icon: Brain },
      { id: "security", label: "Security & Audit", icon: Shield },
      { id: "performance", label: "Performance & Evidence", icon: BarChart3 },
    ],
  },
];

export function Layout({ activeTab, onSelectTab, children }) {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navContent = (
    <div className="flex flex-col h-full">
      <div className="p-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white shadow-sm">
            PO
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-white">
              PlacementOps
            </h1>
            <p className="text-[11px] text-slate-400">Autonomous Campus Ops</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-5" aria-label="Primary Navigation">
        {NAV_GROUPS.map((group) => (
          <div key={group.title}>
            <p className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {group.title}
            </p>
            <div className="space-y-0.5">
              {group.items.map(({ id, label, icon: Icon }) => {
                const active = activeTab === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      onSelectTab(id);
                      setMobileOpen(false);
                    }}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs text-left transition ${
                      active
                        ? "bg-blue-600/20 text-blue-300 border border-blue-500/30 font-medium"
                        : "text-slate-300 hover:bg-slate-800/70 border border-transparent"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-slate-800 space-y-2">
        {user && (
          <div className="flex items-center justify-between gap-2 text-xs">
            <div className="min-w-0">
              <p className="text-slate-200 font-medium truncate">{user.email}</p>
              <p className="text-[11px] text-blue-400 uppercase">{user.role}</p>
            </div>
            <button
              type="button"
              onClick={logout}
              title="Sign out"
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      <aside className="w-64 border-r border-slate-800 bg-slate-900/70 hidden lg:block shrink-0">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 bg-slate-900 border-r border-slate-800 h-full">
            {navContent}
          </div>
          <div
            className="flex-1 bg-slate-950/80"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-800 bg-slate-900/50 px-4 sm:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0 flex-1">
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="lg:hidden p-1.5 rounded-lg text-slate-300 hover:bg-slate-800 shrink-0"
              aria-label="Toggle Menu"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <span className="text-sm font-medium text-slate-200 truncate">
              PlacementOps — Campus Ops
            </span>
          </div>
          <span className="hidden sm:inline-flex shrink-0 text-xs px-2.5 py-1 rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/30">
            Track 1: Autopilot
          </span>
        </header>
        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
