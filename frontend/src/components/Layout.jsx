import { Bot, CheckCircle2, ClipboardList, FileCheck2, Users } from "lucide-react";

const NAV_ITEMS = [
  { label: "System Overview", icon: Bot, active: true },
  { label: "Workflow Runs", icon: ClipboardList, active: false },
  { label: "Approval Queue", icon: CheckCircle2, active: false },
  { label: "Eligible Students", icon: Users, active: false },
  { label: "Audit Reports", icon: FileCheck2, active: false },
];

export function Layout({ children }) {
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
          {NAV_ITEMS.map(({ label, icon: Icon, active }) => (
            <div
              key={label}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm ${
                active
                  ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 font-medium"
                  : "text-slate-400 opacity-60 cursor-not-allowed"
              }`}
              title={active ? label : "Scheduled for upcoming phase"}
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </div>
          ))}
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
            Phase 1: Foundation
          </span>
        </header>
        <main className="flex-1 p-6 max-w-6xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
