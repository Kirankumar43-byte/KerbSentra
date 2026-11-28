import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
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
import { useAuth } from '@/hooks/useAuth';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';

type SeverityFilter = '' | 'low' | 'medium' | 'high' | 'critical';

interface Filters {
  severity: SeverityFilter;
  search: string;
}

const emptyFilters: Filters = { severity: '', search: '' };

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string | null): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function severityVariant(severity: string | null): 'danger' | 'warning' | 'neutral' {
  if (severity === 'critical' || severity === 'high') {
    return 'danger';
  }
  return severity === 'medium' ? 'warning' : 'neutral';
}

function reliabilityVariant(reliability: string): 'success' | 'warning' | 'danger' {
  if (reliability === 'reliable') {
    return 'success';
  }
  return reliability === 'clock_skew' ? 'warning' : 'danger';
}

function dataClassVariant(dataClass: string): 'success' | 'warning' {
  return dataClass === 'lab_live' ? 'success' : 'warning';
}

export function AttackTimelinePage() {
  const { tokens } = useAuth();
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [cursor, setCursor] = useState<string | null>(null);
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    queryKey: ['phase7', 'attack-timeline', filters, cursor],
    queryFn: () =>
      api.timeline(tokens, {
        limit: 100,
        cursor,
        severity: filters.severity || undefined,
        search: filters.search || undefined,
      }),
  });

  const items = query.data?.items ?? [];

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCursor(null);
    setFilters({
      severity: draft.severity,
      search: draft.search.trim(),
    });
  };

  const resetFilters = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setCursor(null);
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Attack Timeline"
        description="Chronological investigation entries assembled from stored events, alerts, evidence, and correlations."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void query.refetch()}
            disabled={query.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm font-medium text-amber-200">
        Reconstructed investigation sequence, not proven attack chain.
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Filter timeline</CardTitle>
          <CardDescription>
            Filters are applied by the timeline API to bounded stored records.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_auto_auto] sm:items-end"
            onSubmit={applyFilters}
          >
            <label className="space-y-1 text-xs text-slate-400">
              Severity
              <select
                className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                value={draft.severity}
                onChange={(event) =>
                  setDraft({ ...draft, severity: event.target.value as SeverityFilter })
                }
              >
                <option value="">All</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </label>
            <div className="space-y-2">
              <Label htmlFor="timeline-search">Search</Label>
              <Input
                id="timeline-search"
                value={draft.search}
                onChange={(event) => setDraft({ ...draft, search: event.target.value })}
                placeholder="identity, asset, event, or action"
              />
            </div>
            <Button type="submit" size="sm" disabled={query.isFetching}>
              Apply
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={resetFilters}>
              Reset
            </Button>
          </form>
        </CardContent>
      </Card>

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Entries</CardTitle>
          <CardDescription>
            Each entry retains a source event ID and a timestamp reliability classification.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {query.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : items.length === 0 ? (
            <UnavailableState
              title="No timeline entries returned"
              reason="No stored records matched the selected timeline filters."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Time</TableHead>
                  <TableHead>Identity</TableHead>
                  <TableHead>Asset</TableHead>
                  <TableHead>Event</TableHead>
                  <TableHead>Action</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Correlations</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Reliability</TableHead>
                  <TableHead>Data class</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((entry) => (
                  <TableRow key={entry.source_event_id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(entry.display_occurred_at ?? entry.occurred_at)}
                    </TableCell>
                    <TableCell>{entry.identity_name ?? '—'}</TableCell>
                    <TableCell>{entry.asset_name ?? '—'}</TableCell>
                    <TableCell>
                      {entry.event_code}
                      <div className="text-xs text-slate-500">{entry.event_source}</div>
                    </TableCell>
                    <TableCell>{entry.action}</TableCell>
                    <TableCell>
                      {entry.severity ? (
                        <Badge variant={severityVariant(entry.severity)}>{entry.severity}</Badge>
                      ) : (
                        '—'
                      )}
                    </TableCell>
                    <TableCell>{entry.correlation_ids.length}</TableCell>
                    <TableCell className="max-w-xs text-xs text-slate-400">
                      {entry.evidence_summary}
                      <div className="font-mono text-slate-500">{entry.source_event_id}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={reliabilityVariant(entry.timestamp_reliability)}>
                        {entry.timestamp_reliability}
                      </Badge>
                      {entry.clock_skew_seconds !== null ? (
                        <div className="text-xs text-slate-500">
                          {entry.clock_skew_seconds}s skew
                        </div>
                      ) : null}
                    </TableCell>
                    <TableCell>
                      <Badge variant={dataClassVariant(entry.data_class)}>{entry.data_class}</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!query.data?.next_cursor || query.isFetching}
              onClick={() => setCursor(query.data?.next_cursor ?? null)}
            >
              Load more
            </Button>
            {cursor ? (
              <Button type="button" variant="ghost" size="sm" onClick={() => setCursor(null)}>
                Reset pagination
              </Button>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Limitations</CardTitle>
          <CardDescription>Constraints reported by the timeline API.</CardDescription>
        </CardHeader>
        <CardContent>
          {(query.data?.limitations.length ?? 0) === 0 ? (
            <p className="text-sm text-slate-500">No limitations were returned.</p>
          ) : (
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
              {(query.data?.limitations ?? []).map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  );
}
