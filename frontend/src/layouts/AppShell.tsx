import { useQuery } from '@tanstack/react-query';
import { LogOut, Menu, UserRound } from 'lucide-react';
import { useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';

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
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';

const pageTitles: Record<string, string> = {
  '/': 'Overview',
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
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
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
    <div className="min-h-screen lg:grid lg:grid-cols-[264px_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-screen lg:block">
        <Sidebar />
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
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-ink-700/70 bg-ink-950/85 px-4 backdrop-blur sm:px-6">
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
            <div className="min-w-0">
              <p className="text-xs tracking-wide text-slate-500 uppercase">KERBSENTRA</p>
              <h1 className="truncate text-base font-semibold text-slate-100">{title}</h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Badge variant={sessionVariant} className="hidden sm:inline-flex">
              {sessionLabel}
            </Badge>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button type="button" variant="outline" size="sm" aria-label="Operator menu">
                  <span className="grid h-6 w-6 place-items-center rounded-full bg-accent-500/15 text-[10px] font-bold text-accent-300">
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
          <div className="mx-auto w-full max-w-7xl space-y-6" data-testid="app-content">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
