import { useQuery } from '@tanstack/react-query';
import { FlaskConical, LogOut, Menu, PanelLeftClose, PanelLeftOpen, UserRound } from 'lucide-react';
import { useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { Sidebar } from '@/components/layout/Sidebar';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { cn } from '@/lib/utils';
import { api } from '@/services/api';

const pageTitles: Record<string, string> = {
  '/dashboard': 'Security Overview',
  '/live-events': 'Live Events',
  '/telemetry-health': 'Telemetry Health',
  '/integrations': 'Integrations',
  '/directory-sync': 'Directory Sync',
  '/identities': 'Identity Inventory',
  '/assets': 'Asset Inventory',
  '/windows-endpoints': 'Windows Endpoints',
  '/lab-authorization': 'Lab Authorization',
  '/detection-rules': 'Detection Rules',
  '/alerts': 'Alerts',
  '/coverage': 'Coverage',
  '/detection-workbench': 'Detection Workbench',
  '/threat-intel': 'Threat Intelligence',
  '/system-health': 'System Health',
  '/administration': 'Administration',
  '/identity-risk': 'Identity Risk',
  '/correlation-graph': 'Correlation Graph',
  '/attack-timeline': 'Attack Timeline',
  '/privileged-identity-exposure': 'Privileged Exposure',
  '/ai-investigations': 'AI Investigations',
  '/incidents': 'Incidents',
  '/response': 'Response Simulation',
  '/profile': 'Operator Profile',
};

const dynamicPageTitles: { pattern: RegExp; title: string }[] = [
  { pattern: /^\/identities\/[^/]+\/risk$/, title: 'Identity Risk Profile' },
  {
    pattern: /^\/identities\/[^/]+\/investigation$/,
    title: 'Identity Investigation',
  },
  {
    pattern: /^\/incidents\/[^/]+$/,
    title: 'Incident Detail',
  },
];

function pageTitleFor(pathname: string): string {
  const dynamicTitle = dynamicPageTitles.find(({ pattern }) => pattern.test(pathname));
  return pageTitles[pathname] ?? dynamicTitle?.title ?? 'KERBSENTRA';
}

function initials(value: string): string {
  const parts = value
    .replace(/@.*$/, '')
    .split(/[._-]+/)
    .filter(Boolean);
  return parts
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('');
}

export function AppShell() {
  const auth = useAuth();
  const user = auth.user;
  const location = useLocation();
  const navigate = useNavigate();
  const demo = useDemoMode();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const title = pageTitleFor(location.pathname);
  const sessionQuery = useQuery({
    queryKey: ['auth', 'session-status'],
    queryFn: () => api.me(auth.tokens),
    enabled: auth.status === 'authenticated',
    retry: false,
    staleTime: 30000,
  });
  const sessionLabel = sessionQuery.isPending
    ? 'Checking session'
    : sessionQuery.isError
      ? 'Session not verified'
      : 'Session verified';
  const sessionVariant = sessionQuery.isError
    ? 'danger'
    : sessionQuery.isPending
      ? 'neutral'
      : 'success';

  const handleLogout = async () => {
    await auth.logout();
    void navigate('/login', { replace: true });
  };

  return (
    <div
      className={cn(
        'min-h-screen bg-canvas lg:grid',
        sidebarCollapsed
          ? 'lg:grid-cols-[76px_minmax(0,1fr)]'
          : 'lg:grid-cols-[264px_minmax(0,1fr)]',
      )}
    >
      <aside className="sticky top-0 hidden h-screen lg:block">
        <Sidebar collapsed={sidebarCollapsed} />
      </aside>

      <Dialog open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
        <DialogContent
          className="max-w-xs overflow-hidden p-0 lg:hidden"
          aria-describedby="mobile-nav-description"
        >
          <DialogHeader className="sr-only">
            <DialogTitle>Navigation</DialogTitle>
            <DialogDescription id="mobile-nav-description">
              Open a KERBSENTRA workspace screen.
            </DialogDescription>
          </DialogHeader>
          <Sidebar onNavigate={() => setMobileNavOpen(false)} />
        </DialogContent>
      </Dialog>

      <div className="flex min-h-screen min-w-0 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-ink-700/70 bg-canvas/90 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open navigation"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="hidden lg:inline-flex"
              aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              onClick={() => setSidebarCollapsed((collapsed) => !collapsed)}
            >
              {sidebarCollapsed ? (
                <PanelLeftOpen className="h-5 w-5" />
              ) : (
                <PanelLeftClose className="h-5 w-5" />
              )}
            </Button>
            <div className="min-w-0">
              <nav aria-label="Breadcrumb" className="mb-1 hidden sm:block">
                <ol className="flex items-center gap-1.5 text-[11px] text-slate-500">
                  <li>
                    <Link to="/dashboard" className="hover:text-brand-cyan">
                      Console
                    </Link>
                  </li>
                  <li aria-hidden="true">/</li>
                  <li aria-current="page" className="text-slate-400">
                    {title}
                  </li>
                </ol>
              </nav>
              <h1 className="truncate text-base font-semibold text-slate-100">{title}</h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
              <Link to="/">Public Site</Link>
            </Button>
            <Badge variant={sessionVariant} className="hidden md:inline-flex">
              {sessionLabel}
            </Badge>
            <Button
              type="button"
              variant={demo.enabled ? 'secondary' : 'outline'}
              size="sm"
              aria-pressed={demo.enabled}
              title="Toggle synthetic demonstration data"
              onClick={() => demo.setEnabled(!demo.enabled)}
              className={cn(
                'gap-2',
                demo.enabled && 'border-amber-500/40 bg-amber-500/15 text-amber-100',
              )}
            >
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">{demo.enabled ? 'Demo on' : 'Demo mode'}</span>
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button type="button" variant="outline" size="sm" aria-label="Operator menu">
                  <span className="grid h-6 w-6 place-items-center rounded-full bg-brand-cyan/15 text-[10px] font-bold text-brand-cyan">
                    {initials(user?.email ?? 'operator')}
                  </span>
                  <span className="hidden max-w-40 truncate sm:inline">{user?.display_name}</span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel className="normal-case tracking-normal">
                  <span className="block truncate text-sm text-slate-200">{user?.email}</span>
                  <span className="block pt-1 text-xs font-normal text-slate-500">
                    {user?.roles.join(', ') || 'No roles assigned'}
                  </span>
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onSelect={() => {
                    void navigate('/profile');
                  }}
                >
                  <UserRound className="h-4 w-4" />
                  Profile
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  className="text-red-300 focus:text-red-200"
                  onSelect={() => {
                    void handleLogout();
                  }}
                >
                  <LogOut className="h-4 w-4" />
                  Sign out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <div
            key={location.pathname}
            className="page-enter mx-auto w-full max-w-7xl space-y-6"
            data-testid="app-content"
          >
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
