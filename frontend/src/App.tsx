import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { ActiveSessionProvider } from "./hooks/useActiveSession";
import { AnalysisWorkspacePage } from "./pages/AnalysisWorkspacePage";
import { JobEvidencePage } from "./pages/JobEvidencePage";
import { LandingPage } from "./pages/LandingPage";
import { MarketOverviewPage } from "./pages/MarketOverviewPage";
import { NewAnalysisPage } from "./pages/NewAnalysisPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SalaryInsightsPage } from "./pages/SalaryInsightsPage";
import { SearchHistoryPage } from "./pages/SearchHistoryPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SkillsIntelligencePage } from "./pages/SkillsIntelligencePage";

export function App() {
  return (
    <BrowserRouter>
      <ActiveSessionProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/overview" element={<MarketOverviewPage />} />
            <Route path="/new" element={<NewAnalysisPage />} />
            <Route path="/history" element={<SearchHistoryPage />} />
            <Route path="/postings" element={<JobEvidencePage />} />
            <Route path="/skills" element={<SkillsIntelligencePage />} />
            <Route path="/salary" element={<SalaryInsightsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/analysis/:threadId" element={<AnalysisWorkspacePage />} />
            <Route path="/analysis/:threadId/evidence" element={<JobEvidencePage />} />
          </Routes>
        </AppShell>
      </ActiveSessionProvider>
    </BrowserRouter>
  );
}

export default App;
