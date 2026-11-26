import { useQuery } from '@tanstack/react-query';
import { Radio, RefreshCw } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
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

interface Filters {
  sourceName: string;
  identityName: string;
  eventCode: string;
}

const emptyFilters: Filters = { sourceName: '', identityName: '', eventCode: '' };

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function outcomeVariant(outcome: string): 'success' | 'danger' | 'warning' {
  if (outcome === 'success') {
    return 'success';
  }
  return outcome === 'failure' ? 'danger' : 'warning';
}

function dataClassVariant(dataClass: string): 'success' | 'warning' | 'neutral' {
  if (dataClass === 'lab_live') {
    return 'success';
  }
  return dataClass === 'synthetic_fixture' ? 'warning' : 'neutral';
}

export function LiveEventsPage() {
  const { tokens } = useAuth();
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [cursor, setCursor] = useState<string | null>(null);

  const eventsQuery = useQuery({
    queryKey: ['telemetry', 'events', filters, cursor],
    queryFn: () =>
      api.events(tokens, {
        limit: 50,
        cursor,
        sourceName: filters.sourceName || undefined,
        identityName: filters.identityName || undefined,
        eventCode: filters.eventCode || undefined,
      }),
    refetchInterval: 15000,
  });

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCursor(null);
    setFilters({
      sourceName: draft.sourceName.trim(),
      identityName: draft.identityName.trim(),
      eventCode: draft.eventCode.trim(),
    });
  };

  const resetFilters = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setCursor(null);
  };

  const events = eventsQuery.data?.items ?? [];
  const nextCursor = eventsQuery.data?.next_cursor ?? null;

  return (
    <>
      <PageHeader
        title="Live events"
        description="Normalized telemetry returned by GET /api/v1/events. Every row comes from stored, authenticated intake; values refresh every 15 seconds."
        actions={
          <Badge variant="neutral" className="gap-1.5">
            <Radio className="h-3.5 w-3.5" />
            API-backed
          </Badge>
        }
      />

      <Card>
        <CardHeader className="gap-4">
          <div>
            <CardTitle>Filters</CardTitle>
            <CardDescription>
              Narrow the event stream by source, identity, or event code.
            </CardDescription>
          </div>
          <form
            onSubmit={applyFilters}
            className="grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_auto_auto] md:items-end"
          >
            <label className="space-y-1 text-xs text-slate-400">
              Source name
              <Input
                value={draft.sourceName}
                onChange={(event) => setDraft({ ...draft, sourceName: event.target.value })}
                placeholder="LAB-WIN-01"
              />
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Identity
              <Input
                value={draft.identityName}
                onChange={(event) => setDraft({ ...draft, identityName: event.target.value })}
                placeholder="Administrator"
              />
            </label>
            <label className="space-y-1 text-xs text-slate-400">
              Event code
              <Input
                value={draft.eventCode}
                onChange={(event) => setDraft({ ...draft, eventCode: event.target.value })}
                placeholder="4624"
              />
            </label>
            <Button type="submit" size="sm" disabled={eventsQuery.isFetching}>
              Apply
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
              Reset
            </Button>
          </form>
        </CardHeader>
      </Card>

      {eventsQuery.error ? (
        <ErrorState
          message={errorMessage(eventsQuery.error)}
          onRetry={() => void eventsQuery.refetch()}
        />
      ) : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Event stream</CardTitle>
            <CardDescription>
              Occurrence time is stored in UTC and rendered in the browser locale.
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void eventsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          {eventsQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : events.length === 0 ? (
            <UnavailableState
              title="No events returned"
              reason="This view shows only normalized events already stored by the ingestion API."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Occurred</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Event</TableHead>
                  <TableHead>Identity</TableHead>
                  <TableHead>Asset</TableHead>
                  <TableHead>Source IP</TableHead>
                  <TableHead>Outcome</TableHead>
                  <TableHead>Class</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {events.map((event) => (
                  <TableRow key={event.id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(event.occurred_at)}
                    </TableCell>
                    <TableCell>
                      <div className="font-medium">{event.source_name}</div>
                      <div className="text-xs text-slate-500">{event.source_type}</div>
                    </TableCell>
                    <TableCell>
                      <div className="font-medium">{event.action}</div>
                      <div className="text-xs text-slate-500">{event.event_code}</div>
                    </TableCell>
                    <TableCell>{event.identity_name ?? '—'}</TableCell>
                    <TableCell>{event.asset_name ?? '—'}</TableCell>
                    <TableCell>{event.source_ip ?? '—'}</TableCell>
                    <TableCell>
                      <Badge variant={outcomeVariant(event.outcome)}>{event.outcome}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={dataClassVariant(event.data_class)}>{event.data_class}</Badge>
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
    </>
  );
}
