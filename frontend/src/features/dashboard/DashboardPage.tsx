import { useQuery } from '@tanstack/react-query';
import { Activity, CalendarClock, CircleAlert, ShieldCheck, Users } from 'lucide-react';
import { useMemo } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { EmptyState } from '@/components/common/EmptyState';
import { PageHeader } from '@/components/common/PageHeader';
import { ErrorState, UnavailableState } from '@/components/common/States';
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline';
import { EventTable } from '@/components/dashboard/EventTable';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { ThreatCard } from '@/components/dashboard/ThreatCard';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { SkeletonLoader } from '@/components/common/SkeletonLoader';
import {
  demoAlerts,
  demoAuditEvents,
  demoEvents,
  demoSessions,
  demoUsers,
  type DemoSeverity,
} from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { AuditLogView, SessionView, UserAdminView } from '@/types/api';

const emptyUsers: UserAdminView[] = [];
const emptySessions: SessionView[] = [];
const emptyAuditEvents: AuditLogView[] = [];

const missingSources = [
  ['Identity Risk', 'Risk scoring requires identity inventory and evidence data.'],
  ['Live Lab', 'No live lab is connected; labeled fixture-backed integration is available.'],
  ['OpenSearch', 'Search and analytics require dedicated infrastructure in a later phase.'],
] as const;

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function severityFromContext(event: AuditLogView): DemoSeverity | undefined {
  const value = event.context.severity;
  return value === 'critical' || value === 'high' || value === 'medium' || value === 'low'
    ? value
    : undefined;
}

export function DashboardPage() {
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const usersQuery = useQuery({
    queryKey: ['admin', 'users'],
    queryFn: () => api.users(tokens),
    enabled: !demoEnabled,
  });
  const sessionsQuery = useQuery({
    queryKey: ['admin', 'sessions'],
    queryFn: () => api.sessions(tokens),
    enabled: !demoEnabled,
  });
  const auditQuery = useQuery({
    queryKey: ['admin', 'audit', 'overview'],
    queryFn: () => api.audit(tokens, { limit: 100 }),
    enabled: !demoEnabled,
    retry: false,
  });

  const errors = demoEnabled
    ? []
    : [usersQuery.error, sessionsQuery.error, auditQuery.error].filter(Boolean);
  const isLoading =
    !demoEnabled && (usersQuery.isPending || sessionsQuery.isPending || auditQuery.isPending);
  const users = demoEnabled ? demoUsers : (usersQuery.data ?? emptyUsers);
  const sessions = demoEnabled ? demoSessions : (sessionsQuery.data ?? emptySessions);
  const auditEvents = demoEnabled ? demoAuditEvents : (auditQuery.data ?? emptyAuditEvents);

  const metrics = useMemo(
    () => ({
      operators: users.length,
      mfaEnabled: users.filter((user) => user.mfa_enabled).length,
      openSessions: sessions.filter((session) => !session.revoked_at).length,
      auditEvents: auditEvents.length,
    }),
    [auditEvents, sessions, users],
  );

  const auditTrend = useMemo(() => {
    const byDay = new Map<string, number>();
    for (const event of auditEvents) {
      const day = event.created_at.slice(0, 10);
      byDay.set(day, (byDay.get(day) ?? 0) + 1);
    }
    return Array.from(byDay.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([day, count]) => ({ day, count }));
  }, [auditEvents]);

  const actorNames = useMemo(
    () => new Map(users.map((user) => [user.id, user.display_name])),
    [users],
  );

  const timelineItems = useMemo(
    () =>
      auditEvents.slice(0, 6).map((event) => ({
        id: event.id,
        title: event.action,
        detail:
          (event.actor_user_id
            ? (actorNames.get(event.actor_user_id) ?? event.actor_user_id)
            : event.actor_type) + ` · ${formatTimestamp(event.created_at)}`,
        time: event.source_ip ?? 'No source IP',
        severity: severityFromContext(event),
      })),
    [actorNames, auditEvents],
  );

  const refetchAll = () => {
    void usersQuery.refetch();
    void sessionsQuery.refetch();
    void auditQuery.refetch();
  };

  return (
    <>
      <PageHeader
        title="Security overview"
        description={
          demoEnabled
            ? 'Synthetic operator, session, alert, and audit records are shown for interface demonstration only.'
            : 'Counts below are derived from operator, session, and audit records returned by the KERBSENTRA API.'
        }
        actions={
          <Badge variant={demoEnabled ? 'warning' : 'neutral'} className="gap-1.5">
            <Activity className="h-3.5 w-3.5" />
            {demoEnabled ? 'Demo data' : 'Live data'}
          </Badge>
        }
      />

      {errors.length > 0 ? (
        <ErrorState message={errorMessage(errors[0])} onRetry={refetchAll} />
      ) : null}

      <section aria-label="Platform metrics">
        {isLoading ? (
          <SkeletonLoader variant="cards" />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: 'Operators', value: metrics.operators, icon: Users, tone: 'cyan' as const },
              {
                label: 'MFA enabled',
                value: metrics.mfaEnabled,
                icon: ShieldCheck,
                tone: 'green' as const,
              },
              {
                label: 'Unrevoked sessions',
                value: metrics.openSessions,
                icon: CalendarClock,
                tone: 'blue' as const,
              },
              {
                label: 'Audit events shown',
                value: metrics.auditEvents,
                icon: CircleAlert,
                tone: 'amber' as const,
              },
            ].map(({ label, value, icon, tone }) => (
              <MetricCard
                key={label}
                label={label}
                value={value}
                icon={icon}
                tone={tone}
                animate={demoEnabled}
                demoLabel={demoEnabled}
                hint={demoEnabled ? 'Synthetic demonstration value.' : undefined}
              />
            ))}
          </div>
        )}
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <Card className="panel-surface">
          <CardHeader>
            <CardTitle>Audit event volume</CardTitle>
            <CardDescription>
              {demoEnabled
                ? 'Daily counts from synthetic audit records.'
                : 'Daily counts from the latest audit records returned by the API.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {isLoading ? (
              <SkeletonLoader variant="chart" />
            ) : auditTrend.length === 0 ? (
              <EmptyState
                title="No audit events to chart"
                description="The chart renders only records returned by GET /api/v1/admin/audit."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={auditTrend} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                  <CartesianGrid stroke="#24334b" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="day" stroke="#64748b" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      background: '#070b14',
                      border: '1px solid #24334b',
                      borderRadius: 8,
                      color: '#e2e8f0',
                    }}
                  />
                  <Bar dataKey="count" name="Audit events" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card className="panel-surface">
          <CardHeader>
            <CardTitle>Recent audit activity</CardTitle>
            <CardDescription>
              {demoEnabled
                ? 'Synthetic audit trail for the demonstration workspace.'
                : 'Most recent records available from the audit API.'}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <SkeletonLoader variant="table" />
            ) : timelineItems.length === 0 ? (
              <EmptyState
                title="No audit activity"
                description="No records were returned for the current operator and filter set."
              />
            ) : (
              <div className="max-h-72 overflow-y-auto pr-1">
                <ActivityTimeline items={timelineItems} />
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {demoEnabled ? (
        <section aria-label="Synthetic threat snapshot" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold tracking-wide text-slate-300 uppercase">
                Synthetic threat snapshot
              </h2>
              <p className="pt-1 text-xs text-slate-500">
                Illustrative alerts and events. No live detection engine output is represented.
              </p>
            </div>
            <Badge variant="warning">Demo data</Badge>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {demoAlerts.map((alert) => (
              <ThreatCard
                key={alert.id}
                title={alert.title}
                description={`${alert.status} · ${alert.rule}`}
                severity={alert.severity}
                tag={alert.mitre.join(' · ')}
              >
                Synthetic alert {alert.id}
              </ThreatCard>
            ))}
          </div>
          <EventTable
            label="Synthetic security events"
            rows={demoEvents.map((event) => ({
              id: event.id,
              title: event.title,
              detail: `${event.source} · ${event.eventId} · ${event.endpoint}`,
              severity: event.severity,
              time: event.observed_at.slice(11, 16),
            }))}
          />
        </section>
      ) : (
        <section aria-label="Data not yet available">
          <div className="mb-3 flex items-center gap-2">
            <h2 className="text-sm font-semibold tracking-wide text-slate-300 uppercase">
              Not available in this build
            </h2>
            <Badge variant="warning">Requires service integration</Badge>
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {missingSources.map(([title, reason]) => (
              <UnavailableState key={title} title={title} reason={reason} />
            ))}
          </div>
        </section>
      )}
    </>
  );
}
