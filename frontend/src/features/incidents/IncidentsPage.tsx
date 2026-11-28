import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useState, type FormEvent } from 'react';

import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { ErrorState, UnavailableState } from '@/components/common/States';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { demoIncidents } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { IncidentQuery, IncidentSeverity, IncidentStatus } from '@/types/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function statusVariant(status: IncidentStatus): 'neutral' | 'warning' | 'success' {
  if (status === 'investigating') {
    return 'warning';
  }
  if (status === 'contained_simulated' || status === 'closed') {
    return 'success';
  }
  return 'neutral';
}

function severityVariant(severity: IncidentSeverity): 'neutral' | 'warning' | 'danger' {
  if (severity === 'high' || severity === 'critical') {
    return 'danger';
  }
  return severity === 'medium' ? 'warning' : 'neutral';
}

export function IncidentsPage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const canWrite = user?.permissions.includes('incidents.write') ?? false;
  const [draftStatus, setDraftStatus] = useState<'' | IncidentStatus>('');
  const [draftSeverity, setDraftSeverity] = useState<'' | IncidentSeverity>('');
  const [filters, setFilters] = useState<IncidentQuery>({ limit: 100 });
  const [cursor, setCursor] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [severity, setSeverity] = useState<IncidentSeverity>('medium');
  const [sourceType, setSourceType] = useState<'alert' | 'event'>('alert');
  const [sourceId, setSourceId] = useState('');

  const incidentsQuery = useQuery({
    queryKey: ['phase9', 'incidents', filters, cursor],
    queryFn: () => api.incidents(tokens, { ...filters, cursor }),
    enabled: !demoEnabled,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      api.createIncident(tokens, {
        title: title.trim(),
        severity,
        ...(sourceType === 'alert' ? { alert_id: sourceId.trim() } : {}),
        ...(sourceType === 'event' ? { normalized_event_id: sourceId.trim() } : {}),
      }),
    onSuccess: (incident) => {
      setTitle('');
      setSourceId('');
      void queryClient.invalidateQueries({ queryKey: ['phase9', 'incidents'] });
      void navigate(`/incidents/${incident.id}`);
    },
  });

  const liveIncidents = incidentsQuery.data?.items ?? [];
  const demoIncidentItems: {
    id: string;
    title: string;
    severity: IncidentSeverity;
    status: IncidentStatus;
    evidence_count: number;
    created_at: string;
  }[] = demoIncidents
    .filter((i) => !filters.status || i.status === filters.status)
    .filter((i) => !filters.severity || i.severity === filters.severity)
    .map((i) => ({
      id: i.id,
      title: i.title,
      severity: i.severity,
      status:
        i.status === 'open' ? 'new' : i.status === 'contained' ? 'contained_simulated' : 'closed',
      evidence_count: 3,
      created_at: i.observed_at,
    }));
  const incidents = demoEnabled ? demoIncidentItems : liveIncidents;
  const mutationError = createMutation.error;

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCursor(null);
    setFilters({
      limit: 100,
      status: draftStatus || undefined,
      severity: draftSeverity || undefined,
    });
  };

  const resetFilters = () => {
    setDraftStatus('');
    setDraftSeverity('');
    setCursor(null);
    setFilters({ limit: 100 });
  };

  const submitIncident = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!title.trim() || !sourceId.trim()) {
      return;
    }
    createMutation.mutate();
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Incidents"
        description="Track investigations from alerts or normalized events, preserve evidence custody, and coordinate simulation-only response approvals."
        actions={
          <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
            {demoEnabled ? 'Demo data' : 'API-backed'}
          </Badge>
        }
      />

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle>Open incident</CardTitle>
            <CardDescription>
              An incident requires either an alert ID or a normalized event ID.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={submitIncident}
              className="grid gap-3 md:grid-cols-2 xl:grid-cols-[2fr_1fr_1fr_2fr_auto] xl:items-end"
            >
              <div className="space-y-1">
                <Label htmlFor="incident-title">Title</Label>
                <Input
                  id="incident-title"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Suspicious privileged logon"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="incident-severity">Severity</Label>
                <select
                  id="incident-severity"
                  className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                  value={severity}
                  onChange={(event) => setSeverity(event.target.value as IncidentSeverity)}
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                  <option value="critical">critical</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="incident-source-type">Source type</Label>
                <select
                  id="incident-source-type"
                  className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                  value={sourceType}
                  onChange={(event) => setSourceType(event.target.value as 'alert' | 'event')}
                >
                  <option value="alert">Alert</option>
                  <option value="event">Normalized event</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="incident-source-id">Source ID</Label>
                <Input
                  id="incident-source-id"
                  value={sourceId}
                  onChange={(event) => setSourceId(event.target.value)}
                  placeholder="UUID"
                />
              </div>
              <Button type="submit" disabled={createMutation.isPending}>
                Create incident
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader className="gap-4">
          <div>
            <CardTitle>Filters</CardTitle>
            <CardDescription>Narrow the incident queue by status or severity.</CardDescription>
          </div>
          <form
            onSubmit={applyFilters}
            className="grid gap-3 md:grid-cols-[1fr_1fr_auto_auto] md:items-end"
          >
            <div className="space-y-1">
              <Label htmlFor="incident-filter-status">Status</Label>
              <select
                id="incident-filter-status"
                className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                value={draftStatus}
                onChange={(event) => setDraftStatus(event.target.value as '' | IncidentStatus)}
              >
                <option value="">All</option>
                <option value="new">new</option>
                <option value="investigating">investigating</option>
                <option value="contained_simulated">contained_simulated</option>
                <option value="closed">closed</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="incident-filter-severity">Severity</Label>
              <select
                id="incident-filter-severity"
                className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                value={draftSeverity}
                onChange={(event) => setDraftSeverity(event.target.value as '' | IncidentSeverity)}
              >
                <option value="">All</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </div>
            <Button type="submit" size="sm" disabled={incidentsQuery.isFetching}>
              Apply
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
              Reset
            </Button>
          </form>
        </CardHeader>
      </Card>

      {!demoEnabled && incidentsQuery.error ? (
        <ErrorState
          message={errorMessage(incidentsQuery.error)}
          onRetry={() => void incidentsQuery.refetch()}
        />
      ) : null}
      {mutationError ? <ErrorState message={errorMessage(mutationError)} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>Incident queue</CardTitle>
          <CardDescription>
            Open an incident to review its timeline, evidence, and response history.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!demoEnabled && incidentsQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : incidents.length === 0 ? (
            <UnavailableState
              title="No incidents"
              reason="No incidents match the current filters."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Incident</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Opened</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {incidents.map((incident) => (
                  <TableRow key={incident.id}>
                    <TableCell>
                      <span className="block font-medium text-slate-100">{incident.title}</span>
                      <span className="block font-mono text-xs text-slate-500">{incident.id}</span>
                    </TableCell>
                    <TableCell>
                      <Badge variant={severityVariant(incident.severity)}>
                        {incident.severity}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(incident.status)}>{incident.status}</Badge>
                    </TableCell>
                    <TableCell>{incident.evidence_count}</TableCell>
                    <TableCell>{formatTimestamp(incident.created_at)}</TableCell>
                    <TableCell className="text-right">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => !demoEnabled && void navigate(`/incidents/${incident.id}`)}
                        disabled={demoEnabled}
                      >
                        {demoEnabled ? 'Demo record' : 'Inspect'}
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
          {incidentsQuery.data?.next_cursor ? (
            <Button
              type="button"
              variant="outline"
              className="mt-4"
              onClick={() => setCursor(incidentsQuery.data?.next_cursor ?? null)}
            >
              Load more
            </Button>
          ) : null}
        </CardContent>
      </Card>
    </>
  );
}
