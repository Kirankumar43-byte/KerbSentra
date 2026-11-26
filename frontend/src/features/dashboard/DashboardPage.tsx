import { useQuery } from '@tanstack/react-query';
import { Activity, CalendarClock, CircleAlert, ShieldCheck, Users } from 'lucide-react';
import { useMemo } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { AuditLogView, SessionView, UserAdminView } from '@/types/api';

const emptyUsers: UserAdminView[] = [];
const emptySessions: SessionView[] = [];
const emptyAuditEvents: AuditLogView[] = [];

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

const missingSources = [
  ['Identity Risk', 'Risk scoring requires identity inventory and evidence data.'],
  ['Live Lab', 'No live lab is connected; labeled fixture-backed integration is available.'],
  ['OpenSearch', 'Search and analytics require dedicated infrastructure in a later phase.'],
] as const;

export function DashboardPage() {
  const { tokens } = useAuth();
  const usersQuery = useQuery({
    queryKey: ['admin', 'users'],
    queryFn: () => api.users(tokens),
  });
  const sessionsQuery = useQuery({
    queryKey: ['admin', 'sessions'],
    queryFn: () => api.sessions(tokens),
  });
  const auditQuery = useQuery({
    queryKey: ['admin', 'audit', 'overview'],
    queryFn: () => api.audit(tokens, { limit: 100 }),
  });

  const errors = [usersQuery.error, sessionsQuery.error, auditQuery.error].filter(Boolean);
  const isLoading = usersQuery.isPending || sessionsQuery.isPending || auditQuery.isPending;
  const users = usersQuery.data ?? emptyUsers;
  const sessions = sessionsQuery.data ?? emptySessions;
  const auditEvents = auditQuery.data ?? emptyAuditEvents;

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

  const refetchAll = () => {
    void usersQuery.refetch();
    void sessionsQuery.refetch();
    void auditQuery.refetch();
  };

  return (
    <>
      <PageHeader
        title="Security overview"
        description="Counts below are derived from operator, session, and audit records returned by the KERBSENTRA API."
        actions={
          <Badge variant="neutral" className="gap-1.5">
            <Activity className="h-3.5 w-3.5" />
            Live data
          </Badge>
        }
      />

      {errors.length > 0 ? (
        <ErrorState message={errorMessage(errors[0])} onRetry={refetchAll} />
      ) : null}

      <section aria-label="Platform metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: 'Operators', value: metrics.operators, icon: Users },
          { label: 'MFA enabled', value: metrics.mfaEnabled, icon: ShieldCheck },
          { label: 'Unrevoked sessions', value: metrics.openSessions, icon: CalendarClock },
          { label: 'Audit events shown', value: metrics.auditEvents, icon: CircleAlert },
        ].map(({ label, value, icon: Icon }) => (
          <Card key={label}>
            <CardHeader className="flex-row items-center justify-between space-y-0 pb-2">
              <CardDescription>{label}</CardDescription>
              <Icon className="h-4 w-4 text-accent-400" aria-hidden="true" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-9 w-16" />
              ) : (
                <p className="text-3xl font-semibold text-slate-100">{value.toLocaleString()}</p>
              )}
            </CardContent>
          </Card>
        ))}
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>Audit event volume</CardTitle>
            <CardDescription>
              Daily counts from the latest audit records returned by the API.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : auditTrend.length === 0 ? (
              <UnavailableState
                title="No audit events to chart"
                reason="The chart renders only records returned by GET /api/v1/admin/audit."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={auditTrend} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                  <CartesianGrid stroke="#1b3358" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="day" stroke="#64748b" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      background: '#071127',
                      border: '1px solid #1b3358',
                      borderRadius: 8,
                      color: '#e2e8f0',
                    }}
                  />
                  <Bar dataKey="count" name="Audit events" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent audit activity</CardTitle>
            <CardDescription>Most recent records available from the audit API.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {isLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : auditEvents.length === 0 ? (
              <UnavailableState title="No audit activity" />
            ) : (
              <div className="max-h-64 overflow-y-auto rounded-lg border border-ink-700/70">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Action</TableHead>
                      <TableHead>Actor</TableHead>
                      <TableHead>When</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {auditEvents.slice(0, 8).map((event: AuditLogView) => (
                      <TableRow key={event.id}>
                        <TableCell className="font-medium">{event.action}</TableCell>
                        <TableCell>
                          {event.actor_user_id
                            ? (actorNames.get(event.actor_user_id) ?? event.actor_user_id)
                            : event.actor_type}
                        </TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {formatTimestamp(event.created_at)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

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
    </>
  );
}
