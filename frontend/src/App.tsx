import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AppShell } from './components/layout/AppShell';
import { LoadingState } from './components/ui/States';

import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { MarketingStudioPage } from './pages/MarketingStudioPage';
import { CampaignsPage } from './pages/CampaignsPage';
import { CampaignOptimizationPage } from './pages/CampaignOptimizationPage';
import { CampaignDetailPage } from './pages/CampaignDetailPage';
import { ContentStudioPage } from './pages/ContentStudioPage';
import { ContentCalendarPage } from './pages/ContentCalendarPage';
import { AudiencePage } from './pages/AudiencePage';
import { CompetitorsPage } from './pages/CompetitorsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { OptimizationPage } from './pages/OptimizationPage';
import { AgentCenterPage } from './pages/AgentCenterPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

function ProtectedRoutes() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#0b111c] flex items-center justify-center">
        <LoadingState message="Loading MARKETMIND AI workspace..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/studio" element={<MarketingStudioPage />} />
        <Route path="/campaign-optimization" element={<CampaignOptimizationPage />} />
        <Route path="/campaigns" element={<CampaignsPage />} />
        <Route path="/campaigns/:id" element={<CampaignDetailPage />} />
        <Route path="/content" element={<ContentStudioPage />} />
        <Route path="/calendar" element={<ContentCalendarPage />} />
        <Route path="/audience" element={<AudiencePage />} />
        <Route path="/competitors" element={<CompetitorsPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/optimization" element={<OptimizationPage />} />
        <Route path="/agents" element={<AgentCenterPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

function LoginRoute() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#0b111c] flex items-center justify-center">
        <LoadingState message="Initializing..." />
      </div>
    );
  }
  if (user) return <Navigate to="/" replace />;
  return <LoginPage />;
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginRoute />} />
              <Route path="/*" element={<ProtectedRoutes />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
