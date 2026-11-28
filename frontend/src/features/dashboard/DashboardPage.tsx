import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  CalendarClock,
  Eye,
  Radar,
  ShieldAlert,
  ShieldCheck,
  Siren,
  UserX,
  Users,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { EmptyState } from '@/components/common/EmptyState';
import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { ErrorState, UnavailableState } from '@/components/common/States';
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline';
import { EventTable } from '@/components/dashboard/EventTable';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { SeverityFilter, type SeverityFilterValue } from '@/components/dashboard/SeverityFilter';
import { SystemHealthPanel } from '@/components/dashboard/SystemHealthPanel';
import { ThreatCard } from '@/components/dashboard/ThreatCard';
import { ThreatNetwork, type ThreatNetworkNode } from '@/components/dashboard/ThreatNetwork';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { SkeletonLoader } from '@/components/common/SkeletonLoader';
import {
  demoAlerts,
  demoAuditEvents,
  demoEndpoints,
  demoEvents,
  demoIdentities,
  demoNetworkEdges,
  demoOverviewMetrics,
  demoSessions,
  demoSeverityDistribution,
  demoTrend,
  demoUsers,
  type DemoSeverity,
} from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion';
import { cn } from '@/lib/utils';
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

const severityLevels: DemoSeverity[] = ['critical', 'high', 'medium', 'low'];

interface SeverityEvent {
  id: string;
  timestamp: string;
  severity?: DemoSeverity;
}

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

function buildNetworkNodes(): ThreatNetworkNode[] {
  const identityNodes = demoIdentities.map((identity, index) => ({
    id: identity.id,
    label: identity.principal,
    kind: 'identity' as const,
    x: 95,
    y: 55 + index * 75,
  }));
  const endpointNodes = demoEndpoints.map((endpoint, index) => ({
    id: endpoint.id,
    label: endpoint.hostname,
    kind: 'endpoint' as const,
    x: 315,
    y: 75 + index * 100,
  }));
  const alertNodes = demoAlerts.map((alert, index) => ({
    id: alert.id,
    label: alert.rule.replace('KS-', '').slice(0, 16),
    kind: 'alert' as const,
    severity: alert.severity,
    x: 535,
    y: 45 + index * 78,
  }));
  return [...identityNodes, ...endpointNodes, ...alertNodes];
}

export function DashboardPage() {
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const reducedMotion = usePrefersReducedMotion();
  const [severityFilter, setSeverityFilter] = useState<SeverityFilterValue>('all');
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
  const healthQuery = useQuery({
    queryKey: ['platform', 'health'],
    queryFn: () => api.health(),
    retry: false,
    staleTime: 30000,
  });
  const readyQuery = useQuery({
    queryKey: ['platform', 'ready'],
    queryFn: () => api.ready(),
    retry: false,
    staleTime: 30000,
  });

  const errors = demoEnabled
    ? []
    : [usersQuery.error, sessionsQuery.error, auditQuery.error].filter(Boolean);
  const isLoading =
    !demoEnabled && (usersQuery.isPending || sessionsQuery.isPending || auditQuery.isPending);
  const users = demoEnabled ? demoUsers : (usersQuery.data ?? emptyUsers);
  const sessions = demoEnabled ? demoSessions : (sessionsQuery.data ?? emptySessions);
  const auditEvents = demoEnabled ? demoAuditEvents : (auditQuery.data ?? emptyAuditEvents);

  const apiMetrics = useMemo(
    () => ({
      operators: users.length,
      mfaEnabled: users.filter((user) => user.mfa_enabled).length,
      openSessions: sessions.filter((session) => !session.revoked_at).length,
      auditEvents: auditEvents.length,
    }),
    [auditEvents, sessions, users],
  );

  const chartEvents = useMemo<SeverityEvent[]>(
    () =>
      demoEnabled
        ? demoEvents.map((event) => ({
            id: event.id,
            timestamp: event.observed_at,
            severity: event.severity,
          }))
        : auditEvents.map((event) => ({
            id: event.id,
            timestamp: event.created_at,
            severity: severityFromContext(event),
          })),
    [auditEvents, demoEnabled],
  );

  const severityCounts = useMemo(() => {
    const counts: Record<SeverityFilterValue, number> = {
      all: chartEvents.length,
      critical: 0,
      high: 0,
      medium: 0,
      low: 0,
    };
    for (const event of chartEvents) {
      if (event.severity) counts[event.severity] += 1;
    }
    return counts;
  }, [chartEvents]);

  const visibleChartEvents = useMemo(
    () =>
      severityFilter === 'all'
        ? chartEvents
        : chartEvents.filter((event) => event.severity === severityFilter),
    [chartEvents, severityFilter],
  );

  const trendData = useMemo(() => {
    if (demoEnabled) return demoTrend;
    const byDay = new Map<string, number>();
    for (const event of visibleChartEvents) {
      const day = event.timestamp.slice(0, 10);
      byDay.set(day, (byDay.get(day) ?? 0) + 1);
    }
    return Array.from(byDay.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([day, count]) => ({ day, count }));
  }, [demoEnabled, visibleChartEvents]);

  const severityDistribution = useMemo(
    () =>
      demoEnabled
        ? demoSeverityDistribution
        : severityLevels.map((severity) => ({
            severity,
            count: severityCounts[severity],
            percentage: chartEvents.length
              ? Math.round((severityCounts[severity] / chartEvents.length) * 100)
              : 0,
          })),
    [chartEvents.length, demoEnabled, severityCounts],
  );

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

  const networkNodes = useMemo(() => buildNetworkNodes(), []);

  const refetchAll = () => {
    void usersQuery.refetch();
    void sessionsQuery.refetch();
    void auditQuery.refetch();
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Security overview"
        description={
          demoEnabled
            ? 'Synthetic operator, session, alert, and audit records are shown for interface demonstration only. Health probes read the real API.'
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
        ) : demoEnabled ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: 'Security alerts',
                value: demoOverviewMetrics.securityAlerts,
                icon: Siren,
                tone: 'amber' as const,
              },
              {
                label: 'Critical alerts',
                value: demoOverviewMetrics.criticalAlerts,
                icon: ShieldAlert,
                tone: 'red' as const,
              },
              {
                label: 'Identity risk indicators',
                value: demoOverviewMetrics.identityRiskIndicators,
                icon: UserX,
                tone: 'violet' as const,
              },
              {
                label: 'Suspicious auth events',
                value: demoOverviewMetrics.suspiciousAuthEvents,
                icon: AlertTriangle,
                tone: 'amber' as const,
              },
              {
                label: 'Failed login patterns',
                value: demoOverviewMetrics.failedLoginPatterns,
                icon: Radar,
                tone: 'blue' as const,
              },
              {
                label: 'Detection activity',
                value: demoOverviewMetrics.detectionActivity,
                icon: ShieldCheck,
                tone: 'cyan' as const,
              },
              {
                label: 'Active investigations',
                value: demoOverviewMetrics.activeInvestigations,
                icon: Eye,
                tone: 'violet' as const,
              },
              {
                label: 'Healthy endpoints',
                value: demoOverviewMetrics.endpointStatusHealthy,
                icon: Activity,
                tone: 'green' as const,
              },
            ].map((card, index) => (
              <MetricCard
                key={card.label}
                enterDelay={index * 55}
                label={card.label}
                value={card.value}
                icon={card.icon}
                tone={card.tone}
                animate
                demoLabel
                hint="Synthetic demonstration value."
              />
            ))}
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: 'Operators',
                value: apiMetrics.operators,
                icon: Users,
                tone: 'cyan' as const,
              },
              {
                label: 'MFA enabled',
                value: apiMetrics.mfaEnabled,
                icon: ShieldCheck,
                tone: 'green' as const,
              },
              {
                label: 'Unrevoked sessions',
                value: apiMetrics.openSessions,
                icon: CalendarClock,
                tone: 'blue' as const,
              },
              {
                label: 'Audit events shown',
                value: apiMetrics.auditEvents,
                icon: Activity,
                tone: 'amber' as const,
                trend: trendData.map((p) => p.count),
              },
            ].map((card, index) => (
              <MetricCard
                key={card.label}
                enterDelay={index * 70}
                label={card.label}
                value={card.value}
                icon={card.icon}
                tone={card.tone}
                trend={'trend' in card ? card.trend : undefined}
                hint="Value derived from authenticated API records."
              />
            ))}
          </div>
        )}
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <Card className="panel-surface">
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>Event volume</CardTitle>
                <CardDescription>
                  {demoEnabled
                    ? 'Daily counts from synthetic security events with severity filters.'
                    : 'Daily counts from audit records with severity from audit context.'}
                </CardDescription>
              </div>
              <SeverityFilter
                value={severityFilter}
                onChange={setSeverityFilter}
                counts={severityCounts}
              />
            </div>
          </CardHeader>
          <CardContent className="h-72">
            {isLoading ? (
              <SkeletonLoader variant="chart" />
            ) : trendData.length === 0 ? (
              <EmptyState
                title="No events to chart"
                description={
                  demoEnabled
                    ? 'No synthetic events match the selected severity.'
                    : 'This chart renders only severity data returned by the audit API.'
                }
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trendData} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                  <CartesianGrid
                    stroke="var(--chart-grid)"
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis dataKey="day" stroke="var(--chart-axis)" fontSize={11} tickLine={false} />
                  <YAxis
                    stroke="var(--chart-axis)"
                    fontSize={11}
                    allowDecimals={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      background: 'var(--chart-tooltip-background)',
                      border: '1px solid var(--chart-tooltip-border)',
                      borderRadius: 8,
                      color: 'var(--chart-tooltip-text)',
                    }}
                  />
                  <Bar
                    dataKey="count"
                    name="Events"
                    fill="var(--chart-series)"
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={!reducedMotion}
                  />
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

      <SystemHealthPanel
        health={healthQuery.data}
        ready={readyQuery.data}
        isLoading={healthQuery.isPending || readyQuery.isPending}
        error={healthQuery.error ?? readyQuery.error}
        demoEnabled={demoEnabled}
      />

      {demoEnabled ? (
        <section aria-label="Synthetic threat snapshot" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold tracking-wide text-slate-300 uppercase">
                Synthetic threat snapshot
              </h2>
              <p className="pt-1 text-xs text-slate-500">
                Illustrative alerts, relationships, and events. No live detection engine output is
                represented.
              </p>
            </div>
            <Badge variant="warning">Demo data</Badge>
          </div>
          <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-4">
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
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(260px,0.6fr)]">
            <Card className="panel-surface">
              <CardHeader>
                <CardTitle>Synthetic relationship map</CardTitle>
                <CardDescription>
                  Illustrative links between demo identities, endpoints, and alerts.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ThreatNetwork
                  nodes={networkNodes}
                  edges={demoNetworkEdges}
                  label="Synthetic relationship map of demo identities, endpoints, and alerts"
                />
              </CardContent>
            </Card>
            <Card className="panel-surface">
              <CardHeader>
                <CardTitle>Severity distribution</CardTitle>
                <CardDescription>
                  Synthetic events in the selected workspace snapshot.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {severityDistribution.map(({ severity, count, percentage }) => (
                  <div key={severity} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-300 capitalize">{severity}</span>
                      <span className="font-mono text-slate-500">
                        {count} · {percentage}%
                      </span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-ink-800">
                      <div
                        className={cn(
                          'h-full rounded-full',
                          severity === 'critical' && 'bg-severity-critical',
                          severity === 'high' && 'bg-severity-high',
                          severity === 'medium' && 'bg-severity-medium',
                          severity === 'low' && 'bg-severity-low',
                        )}
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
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
