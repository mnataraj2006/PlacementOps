import { useState } from "react";
import { ApprovalCenterPanel } from "./components/ApprovalCenterPanel";
import { DocumentIngestionPanel } from "./components/DocumentIngestionPanel";
import { EligibilityPanel } from "./components/EligibilityPanel";
import { IntegrationsPanel } from "./components/IntegrationsPanel";
import { Layout } from "./components/Layout";
import { MemoryAndJobsPanel } from "./components/MemoryAndJobsPanel";
import { SecurityDashboardPanel } from "./components/SecurityDashboardPanel";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AgentMonitorPage } from "./pages/AgentMonitorPage";
import { DriveDetailsPage } from "./pages/DriveDetailsPage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PerformanceEvidencePage } from "./pages/PerformanceEvidencePage";
import { RecruitmentInboxPage } from "./pages/RecruitmentInboxPage";
import { RegistrationsPage } from "./pages/RegistrationsPage";
import { StudentsPage } from "./pages/StudentsPage";

function AuthenticatedApp() {
  const { user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState("overview");
  const [activeRunUuid, setActiveRunUuid] = useState("");

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-sm text-slate-400">
        Verifying session...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  function handleRunStarted(runUuid) {
    setActiveRunUuid(runUuid);
    setActiveTab("agent");
  }

  return (
    <Layout activeTab={activeTab} onSelectTab={setActiveTab}>
      {activeTab === "overview" && <OverviewPage onNavigate={setActiveTab} />}
      {activeTab === "agent" && (
        <AgentMonitorPage
          initialRunUuid={activeRunUuid}
          onOpenApprovals={() => setActiveTab("approvals")}
        />
      )}
      {activeTab === "approvals" && <ApprovalCenterPanel />}
      {activeTab === "inbox" && <RecruitmentInboxPage onRunStarted={handleRunStarted} />}
      {activeTab === "ingestion" && <DocumentIngestionPanel onRunStarted={handleRunStarted} />}
      {activeTab === "drives" && <DriveDetailsPage />}
      {activeTab === "eligibility" && <EligibilityPanel />}
      {activeTab === "students" && <StudentsPage />}
      {activeTab === "registrations" && <RegistrationsPage />}
      {activeTab === "jobs" && <MemoryAndJobsPanel view="jobs" />}
      {activeTab === "integrations" && <IntegrationsPanel />}
      {activeTab === "memory" && <MemoryAndJobsPanel view="memory" />}
      {activeTab === "security" && <SecurityDashboardPanel />}
      {activeTab === "performance" && <PerformanceEvidencePage />}
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AuthenticatedApp />
    </AuthProvider>
  );
}
