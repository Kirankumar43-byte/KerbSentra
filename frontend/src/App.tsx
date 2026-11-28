import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, Suspense } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';

import { DemoBanner } from '@/components/common/DemoBanner';
import { LoadingScreen } from '@/components/common/LoadingScreen';
import { AuthProvider } from '@/features/auth/AuthProvider';
import { RequireAuth } from '@/features/auth/RequireAuth';
import { RequirePermission } from '@/features/auth/RequirePermission';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { DemoModeProvider } from '@/features/demo/DemoModeProvider';
import { ThemeModeProvider } from '@/features/theme/ThemeModeProvider';
import { useAuth } from '@/hooks/useAuth';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 10000,
    },
    mutations: {
      retry: 0,
    },
  },
});

const HomePage = lazy(() =>
  import('@/pages/HomePage').then((module) => ({ default: module.HomePage })),
);
const DemoPage = lazy(() =>
  import('@/pages/DemoPage').then((module) => ({ default: module.DemoPage })),
);
const LoginPage = lazy(() =>
  import('@/pages/LoginPage').then((module) => ({ default: module.LoginPage })),
);
const AppShell = lazy(() =>
  import('@/layouts/AppShell').then((module) => ({ default: module.AppShell })),
);
const AIInvestigationPage = lazy(() =>
  import('@/features/ai/AIInvestigationPage').then((module) => ({
    default: module.AIInvestigationPage,
  })),
);
const AdministrationPage = lazy(() =>
  import('@/features/dashboard/AdministrationPage').then((module) => ({
    default: module.AdministrationPage,
  })),
);
const DashboardPage = lazy(() =>
  import('@/features/dashboard/DashboardPage').then((module) => ({
    default: module.DashboardPage,
  })),
);
const AlertsPage = lazy(() =>
  import('@/features/detections/AlertsPage').then((module) => ({ default: module.AlertsPage })),
);
const CoveragePage = lazy(() =>
  import('@/features/detections/CoveragePage').then((module) => ({ default: module.CoveragePage })),
);
const DetectionRulesPage = lazy(() =>
  import('@/features/detections/DetectionRulesPage').then((module) => ({
    default: module.DetectionRulesPage,
  })),
);
const DetectionWorkbenchPage = lazy(() =>
  import('@/features/detections/DetectionWorkbenchPage').then((module) => ({
    default: module.DetectionWorkbenchPage,
  })),
);
const ThreatIntelPage = lazy(() =>
  import('@/features/intel/ThreatIntelPage').then((module) => ({
    default: module.ThreatIntelPage,
  })),
);
const LiveEventsPage = lazy(() =>
  import('@/features/events/LiveEventsPage').then((module) => ({ default: module.LiveEventsPage })),
);
const AssetInventoryPage = lazy(() =>
  import('@/features/integrations/AssetInventoryPage').then((module) => ({
    default: module.AssetInventoryPage,
  })),
);
const DirectorySyncPage = lazy(() =>
  import('@/features/integrations/DirectorySyncPage').then((module) => ({
    default: module.DirectorySyncPage,
  })),
);
const IdentityInventoryPage = lazy(() =>
  import('@/features/integrations/IdentityInventoryPage').then((module) => ({
    default: module.IdentityInventoryPage,
  })),
);
const IntegrationsPage = lazy(() =>
  import('@/features/integrations/IntegrationsPage').then((module) => ({
    default: module.IntegrationsPage,
  })),
);
const LabAuthorizationPage = lazy(() =>
  import('@/features/integrations/LabAuthorizationPage').then((module) => ({
    default: module.LabAuthorizationPage,
  })),
);
const WindowsEndpointsPage = lazy(() =>
  import('@/features/integrations/WindowsEndpointsPage').then((module) => ({
    default: module.WindowsEndpointsPage,
  })),
);
const SystemHealthPage = lazy(() =>
  import('@/features/health/SystemHealthPage').then((module) => ({
    default: module.SystemHealthPage,
  })),
);
const AttackTimelinePage = lazy(() =>
  import('@/features/identity/AttackTimelinePage').then((module) => ({
    default: module.AttackTimelinePage,
  })),
);
const CorrelationGraphPage = lazy(() =>
  import('@/features/identity/CorrelationGraphPage').then((module) => ({
    default: module.CorrelationGraphPage,
  })),
);
const IdentityInvestigationPage = lazy(() =>
  import('@/features/identity/IdentityInvestigationPage').then((module) => ({
    default: module.IdentityInvestigationPage,
  })),
);
const IdentityRiskOverviewPage = lazy(() =>
  import('@/features/identity/IdentityRiskOverviewPage').then((module) => ({
    default: module.IdentityRiskOverviewPage,
  })),
);
const IdentityRiskProfilePage = lazy(() =>
  import('@/features/identity/IdentityRiskProfilePage').then((module) => ({
    default: module.IdentityRiskProfilePage,
  })),
);
const PrivilegedIdentityExposurePage = lazy(() =>
  import('@/features/identity/PrivilegedIdentityExposurePage').then((module) => ({
    default: module.PrivilegedIdentityExposurePage,
  })),
);
const IncidentDetailPage = lazy(() =>
  import('@/features/incidents/IncidentDetailPage').then((module) => ({
    default: module.IncidentDetailPage,
  })),
);
const IncidentsPage = lazy(() =>
  import('@/features/incidents/IncidentsPage').then((module) => ({
    default: module.IncidentsPage,
  })),
);
const ResponsePage = lazy(() =>
  import('@/features/incidents/ResponsePage').then((module) => ({ default: module.ResponsePage })),
);
const ProfilePage = lazy(() =>
  import('@/features/profile/ProfilePage').then((module) => ({ default: module.ProfilePage })),
);
const TelemetryHealthPage = lazy(() =>
  import('@/features/telemetry/TelemetryHealthPage').then((module) => ({
    default: module.TelemetryHealthPage,
  })),
);

function LoginRoute() {
  const { status } = useAuth();
  if (status === 'authenticated') {
    return <Navigate to="/dashboard" replace />;
  }
  return <LoginPage />;
}

function GlobalDemoBanner() {
  const { enabled } = useDemoMode();
  return enabled ? <DemoBanner /> : null;
}

function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center">
      <p className="text-5xl font-semibold text-accent-400">404</p>
      <p className="text-slate-300">That route does not exist in the KERBSENTRA platform.</p>
      <Link
        to="/"
        className="rounded-md border border-ink-700 px-4 py-2 text-sm text-slate-200 hover:bg-ink-800"
      >
        Return home
      </Link>
    </div>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <ThemeModeProvider>
            <DemoModeProvider>
              <Suspense fallback={<LoadingScreen label="Loading console" />}>
                <GlobalDemoBanner />
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/demo" element={<DemoPage />} />
                  <Route path="/login" element={<LoginRoute />} />
                  <Route element={<RequireAuth />}>
                    <Route element={<AppShell />}>
                      <Route element={<RequirePermission permissions={['users.read']} />}>
                        <Route path="dashboard" element={<DashboardPage />} />
                        <Route path="administration" element={<AdministrationPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['events.read']} />}>
                        <Route path="live-events" element={<LiveEventsPage />} />
                        <Route path="attack-timeline" element={<AttackTimelinePage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['telemetry.read']} />}>
                        <Route path="telemetry-health" element={<TelemetryHealthPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['integrations.read']} />}>
                        <Route path="integrations" element={<IntegrationsPage />} />
                        <Route path="directory-sync" element={<DirectorySyncPage />} />
                        <Route path="lab-authorization" element={<LabAuthorizationPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['identities.read']} />}>
                        <Route path="identities" element={<IdentityInventoryPage />} />
                        <Route path="identity-risk" element={<IdentityRiskOverviewPage />} />
                        <Route
                          path="identities/:identityId/risk"
                          element={<IdentityRiskProfilePage />}
                        />
                        <Route
                          path="identities/:identityId/investigation"
                          element={<IdentityInvestigationPage />}
                        />
                        <Route
                          path="privileged-identity-exposure"
                          element={<PrivilegedIdentityExposurePage />}
                        />
                      </Route>
                      <Route element={<RequirePermission permissions={['assets.read']} />}>
                        <Route path="assets" element={<AssetInventoryPage />} />
                        <Route path="windows-endpoints" element={<WindowsEndpointsPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['rules.read']} />}>
                        <Route path="detection-rules" element={<DetectionRulesPage />} />
                        <Route path="coverage" element={<CoveragePage />} />
                        <Route path="detection-workbench" element={<DetectionWorkbenchPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['alerts.read']} />}>
                        <Route path="alerts" element={<AlertsPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['incidents.read']} />}>
                        <Route path="incidents" element={<IncidentsPage />} />
                        <Route path="incidents/:incidentId" element={<IncidentDetailPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['response.read']} />}>
                        <Route path="response" element={<ResponsePage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['intel.read']} />}>
                        <Route path="threat-intel" element={<ThreatIntelPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['graph.read']} />}>
                        <Route path="correlation-graph" element={<CorrelationGraphPage />} />
                      </Route>
                      <Route element={<RequirePermission permissions={['ai.read']} />}>
                        <Route path="ai-investigations" element={<AIInvestigationPage />} />
                      </Route>
                      <Route path="system-health" element={<SystemHealthPage />} />
                      <Route path="profile" element={<ProfilePage />} />
                    </Route>
                  </Route>
                  <Route path="*" element={<NotFoundPage />} />
                </Routes>
              </Suspense>
            </DemoModeProvider>
          </ThemeModeProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
