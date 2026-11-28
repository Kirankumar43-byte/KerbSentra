import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { DemoBanner } from '@/components/common/DemoBanner';
import { ErrorState, UnavailableState } from '@/components/common/States';
import { PageHeader } from '@/components/common/PageHeader';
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
import { demoAlerts, demoDetections } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { AlertStatus, FeedbackLabel } from '@/types/api';

interface Filters {
  status: string;
  severity: string;
  ruleKey: string;
  identityName: string;
  assetName: string;
}

const emptyFilters: Filters = {
  status: '',
  severity: '',
  ruleKey: '',
  identityName: '',
  assetName: '',
};

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function statusVariant(status: string): 'success' | 'warning' | 'neutral' | 'danger' {
  if (status === 'resolved') {
    return 'success';
  }
  if (status === 'investigating') {
    return 'warning';
  }
  if (status === 'false_positive') {
    return 'danger';
  }
  return 'neutral';
}

function severityVariant(severity: string): 'danger' | 'warning' | 'neutral' {
  if (severity === 'critical' || severity === 'high') {
    return 'danger';
  }
  return severity === 'medium' ? 'warning' : 'neutral';
}

export function AlertsPage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const queryClient = useQueryClient();
  const canManage = user?.permissions.includes('alerts.feedback') ?? false;
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [cursor, setCursor] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [status, setStatus] = useState<AlertStatus | ''>('');
  const [assignedTo, setAssignedTo] = useState('');
  const [feedbackLabel, setFeedbackLabel] = useState<FeedbackLabel>('true_positive');
  const [feedbackReason, setFeedbackReason] = useState('');
  const [note, setNote] = useState('');

  const alertsQuery = useQuery({
    queryKey: ['detections', 'alerts', filters, cursor],
    queryFn: () =>
      api.alerts(tokens, {
        limit: 50,
        cursor,
        status: filters.status || undefined,
        severity: filters.severity || undefined,
        ruleKey: filters.ruleKey || undefined,
        identityName: filters.identityName || undefined,
        assetName: filters.assetName || undefined,
      }),
    enabled: !demoEnabled,
  });

  const detailQuery = useQuery({
    queryKey: ['detections', 'alert', selectedId],
    queryFn: () => api.alertDetail(tokens, selectedId ?? ''),
    enabled: selectedId !== null,
  });

  const refreshDetail = () => {
    if (selectedId) {
      void queryClient.invalidateQueries({ queryKey: ['detections', 'alert', selectedId] });
    }
    void queryClient.invalidateQueries({ queryKey: ['detections', 'alerts'] });
  };

  const updateMutation = useMutation({
    mutationFn: () =>
      api.updateAlert(tokens, selectedId ?? '', {
        ...(status ? { status } : {}),
        ...(assignedTo.trim() ? { assigned_to: assignedTo.trim() } : {}),
      }),
    onSuccess: refreshDetail,
  });

  const feedbackMutation = useMutation({
    mutationFn: () =>
      api.alertFeedback(tokens, selectedId ?? '', {
        label: feedbackLabel,
        ...(feedbackReason.trim() ? { reason: feedbackReason.trim() } : {}),
      }),
    onSuccess: () => {
      setFeedbackReason('');
      refreshDetail();
    },
  });

  const noteMutation = useMutation({
    mutationFn: () => api.alertNote(tokens, selectedId ?? '', { note }),
    onSuccess: () => {
      setNote('');
      refreshDetail();
    },
  });

  const liveAlerts = alertsQuery.data?.items ?? [];
  const detail = detailQuery.data;
  const nextCursor = alertsQuery.data?.next_cursor ?? null;
  const alerts = demoEnabled
    ? demoAlerts.map((a) => ({
        id: a.id,
        detected_at: a.observed_at,
        rule_key: a.rule,
        rule_version: 'v1',
        severity: a.severity,
        status: a.status,
        identity_name: demoDetections[0]?.name ? undefined : undefined,
        asset_name: undefined,
        evidence: [{ id: `ev-${a.id}` }],
      }))
    : liveAlerts;

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCursor(null);
    setFilters({
      status: draft.status,
      severity: draft.severity,
      ruleKey: draft.ruleKey.trim(),
      identityName: draft.identityName.trim(),
      assetName: draft.assetName.trim(),
    });
  };

  const resetFilters = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setCursor(null);
  };

  const selectAlert = (alertId: string) => {
    setSelectedId(alertId);
    setStatus('');
    setAssignedTo('');
    setFeedbackReason('');
    setNote('');
  };

  const mutationError = [updateMutation, feedbackMutation, noteMutation].find(
    (mutation) => mutation.isError,
  )?.error;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Alerts"
        description={
          demoEnabled
            ? 'Synthetic alert queue for demonstration. No live detection engine output is represented.'
            : 'Deterministic detections produced by replay over stored normalized events. Alert entities remain text references until identity and asset phases are implemented.'
        }
        actions={
          <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
            {demoEnabled ? 'Demo data' : 'API-backed'}
          </Badge>
        }
      />

      <Card>
        <CardHeader className="gap-4">
          <div>
            <CardTitle>Filters</CardTitle>
            <CardDescription>
              Narrow alerts by status, severity, rule, identity, or asset.
            </CardDescription>
          </div>
          <form
            onSubmit={applyFilters}
            className="grid gap-3 md:grid-cols-3 xl:grid-cols-[repeat(5,minmax(0,1fr))_auto_auto] xl:items-end"
          >
            <label className="space-y-1 text-xs text-slate-400">
              Status
              <select
                className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                value={draft.status}
                onChange={(event) => setDraft({ ...draft, status: event.target.value })}
              >
                <option value="">All</option>
                <option value="new">new</option>
                <option value="investigating">investigating</option>
                <option value="resolved">resolved</option>
                <option value="false_positive">false_positive</option>
              </select>
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Severity
              <select
                className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                value={draft.severity}
                onChange={(event) => setDraft({ ...draft, severity: event.target.value })}
              >
                <option value="">All</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Rule key
              <Input
                value={draft.ruleKey}
                onChange={(event) => setDraft({ ...draft, ruleKey: event.target.value })}
              />
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Identity
              <Input
                value={draft.identityName}
                onChange={(event) => setDraft({ ...draft, identityName: event.target.value })}
              />
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Asset
              <Input
                value={draft.assetName}
                onChange={(event) => setDraft({ ...draft, assetName: event.target.value })}
              />
            </label>
            <Button type="submit" size="sm" disabled={alertsQuery.isFetching}>
              Apply
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
              Reset
            </Button>
          </form>
        </CardHeader>
      </Card>

      {alertsQuery.error ? (
        <ErrorState
          message={errorMessage(alertsQuery.error)}
          onRetry={() => void alertsQuery.refetch()}
        />
      ) : null}
      {mutationError ? <ErrorState message={errorMessage(mutationError)} /> : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Alert queue</CardTitle>
            <CardDescription>
              Select an alert to inspect evidence and record analyst feedback.
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void alertsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          {alertsQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : alerts.length === 0 ? (
            <UnavailableState
              title="No alerts returned"
              reason="Alerts are created only by replay over stored normalized events."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Detected</TableHead>
                  <TableHead>Rule</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Identity</TableHead>
                  <TableHead>Asset</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {alerts.map((alert) => (
                  <TableRow key={alert.id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(alert.detected_at)}
                    </TableCell>
                    <TableCell>
                      <div className="font-medium">{alert.rule_key}</div>
                      <div className="text-xs text-slate-500">{alert.rule_version}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={severityVariant(alert.severity)}>{alert.severity}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(alert.status)}>{alert.status}</Badge>
                    </TableCell>
                    <TableCell>{alert.identity_name ?? '—'}</TableCell>
                    <TableCell>{alert.asset_name ?? '—'}</TableCell>
                    <TableCell>{alert.evidence.length}</TableCell>
                    <TableCell>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => selectAlert(alert.id)}
                      >
                        Inspect
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
          {nextCursor ? (
            <div className="flex justify-end">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setCursor(nextCursor)}
              >
                Load more
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {selectedId ? (
        detailQuery.isPending ? (
          <Card>
            <CardContent className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </CardContent>
          </Card>
        ) : detailQuery.error ? (
          <ErrorState
            message={errorMessage(detailQuery.error)}
            onRetry={() => void detailQuery.refetch()}
          />
        ) : detail ? (
          <>
            <Card>
              <CardHeader>
                <CardTitle>{detail.title}</CardTitle>
                <CardDescription>
                  {detail.rule_key} {detail.rule_version} · dedupe {detail.dedupe_key}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3 sm:grid-cols-4">
                <div>
                  <p className="text-xs text-slate-500">Occurred</p>
                  <p className="text-sm text-slate-200">{formatTimestamp(detail.occurred_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Status</p>
                  <p className="text-sm text-slate-200">{detail.status}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Assigned</p>
                  <p className="text-sm text-slate-200">{detail.assigned_to ?? 'unassigned'}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Techniques</p>
                  <p className="text-sm text-slate-200">
                    {detail.mitre_techniques.map((item) => item.id).join(', ') || '—'}
                  </p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Evidence</CardTitle>
                <CardDescription>
                  Every evidence row links to a normalized event retained by the ingestion API.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Occurred</TableHead>
                      <TableHead>Provider</TableHead>
                      <TableHead>Event</TableHead>
                      <TableHead>Action</TableHead>
                      <TableHead>Identity</TableHead>
                      <TableHead>Source IP</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {detail.evidence.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(item.event.occurred_at)}
                        </TableCell>
                        <TableCell>{item.event.provider}</TableCell>
                        <TableCell>{item.event.event_code}</TableCell>
                        <TableCell>{item.event.action}</TableCell>
                        <TableCell>{item.event.identity_name ?? '—'}</TableCell>
                        <TableCell>{item.event.source_ip ?? '—'}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            {canManage ? (
              <Card>
                <CardHeader>
                  <CardTitle>Analyst actions</CardTitle>
                  <CardDescription>
                    Status, assignment, notes, and feedback require alerts.feedback permission.
                  </CardDescription>
                </CardHeader>
                <CardContent className="grid gap-6 lg:grid-cols-3">
                  <form
                    className="space-y-3"
                    onSubmit={(event) => {
                      event.preventDefault();
                      updateMutation.mutate();
                    }}
                  >
                    <div className="space-y-1">
                      <Label htmlFor="alert-status">Status</Label>
                      <select
                        id="alert-status"
                        className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                        value={status}
                        onChange={(event) => setStatus(event.target.value as AlertStatus | '')}
                      >
                        <option value="">Keep current</option>
                        <option value="new">new</option>
                        <option value="investigating">investigating</option>
                        <option value="resolved">resolved</option>
                        <option value="false_positive">false_positive</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="alert-assignment">Assigned to</Label>
                      <Input
                        id="alert-assignment"
                        value={assignedTo}
                        onChange={(event) => setAssignedTo(event.target.value)}
                        placeholder="analyst@example.com"
                      />
                    </div>
                    <Button type="submit" size="sm" disabled={updateMutation.isPending}>
                      Update alert
                    </Button>
                  </form>

                  <form
                    className="space-y-3"
                    onSubmit={(event) => {
                      event.preventDefault();
                      feedbackMutation.mutate();
                    }}
                  >
                    <div className="space-y-1">
                      <Label htmlFor="feedback-label">Feedback label</Label>
                      <select
                        id="feedback-label"
                        className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                        value={feedbackLabel}
                        onChange={(event) => setFeedbackLabel(event.target.value as FeedbackLabel)}
                      >
                        <option value="true_positive">true_positive</option>
                        <option value="false_positive">false_positive</option>
                        <option value="benign_true_positive">benign_true_positive</option>
                        <option value="uncategorized">uncategorized</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="feedback-reason">Reason</Label>
                      <Input
                        id="feedback-reason"
                        value={feedbackReason}
                        onChange={(event) => setFeedbackReason(event.target.value)}
                      />
                    </div>
                    <Button type="submit" size="sm" disabled={feedbackMutation.isPending}>
                      Record feedback
                    </Button>
                  </form>

                  <form
                    className="space-y-3"
                    onSubmit={(event) => {
                      event.preventDefault();
                      noteMutation.mutate();
                    }}
                  >
                    <div className="space-y-1">
                      <Label htmlFor="alert-note">Investigation note</Label>
                      <Input
                        id="alert-note"
                        value={note}
                        onChange={(event) => setNote(event.target.value)}
                        required
                      />
                    </div>
                    <Button type="submit" size="sm" disabled={noteMutation.isPending}>
                      Add note
                    </Button>
                  </form>
                </CardContent>
              </Card>
            ) : null}

            <Card>
              <CardHeader>
                <CardTitle>Analyst record</CardTitle>
                <CardDescription>Notes and feedback stored with this alert.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-6 lg:grid-cols-2">
                <div className="space-y-2">
                  <p className="text-sm font-medium text-slate-200">Notes</p>
                  {detail.notes.length === 0 ? (
                    <p className="text-xs text-slate-500">No notes recorded.</p>
                  ) : (
                    detail.notes.map((item) => (
                      <div key={item.id} className="rounded-md border border-ink-700 p-3 text-xs">
                        <p className="text-slate-200">{item.note}</p>
                        <p className="pt-1 text-slate-500">{formatTimestamp(item.created_at)}</p>
                      </div>
                    ))
                  )}
                </div>
                <div className="space-y-2">
                  <p className="text-sm font-medium text-slate-200">Feedback</p>
                  {detail.feedback.length === 0 ? (
                    <p className="text-xs text-slate-500">No feedback recorded.</p>
                  ) : (
                    detail.feedback.map((item) => (
                      <div key={item.id} className="rounded-md border border-ink-700 p-3 text-xs">
                        <Badge variant="neutral">{item.label}</Badge>
                        {item.reason ? <p className="pt-2 text-slate-200">{item.reason}</p> : null}
                        <p className="pt-1 text-slate-500">{formatTimestamp(item.created_at)}</p>
                      </div>
                    ))
                  )}
                </div>
              </CardContent>
            </Card>
          </>
        ) : null
      ) : (
        <UnavailableState
          title="No alert selected"
          reason="Choose an alert from the queue to inspect evidence and analyst history."
        />
      )}
    </>
  );
}
