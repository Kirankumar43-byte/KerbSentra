import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';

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
import { demoIdentityRiskProfiles } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';
import type { AnalyticsOperationResult } from '@/types/api';

interface Filters {
  category: string;
  status: string;
}

const emptyFilters: Filters = { category: '', status: '' };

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

function categoryVariant(category: string): 'success' | 'warning' | 'danger' | 'neutral' {
  if (category === 'Low') {
    return 'success';
  }
  if (category === 'Guarded' || category === 'Elevated') {
    return 'warning';
  }
  if (category === 'High' || category === 'Critical') {
    return 'danger';
  }
  return 'neutral';
}

function statusVariant(status: string): 'success' | 'warning' | 'neutral' {
  if (status === 'observed') {
    return 'success';
  }
  return status === 'potential' ? 'warning' : 'neutral';
}

function unique(values: string[]): string[] {
  return Array.from(new Set(values));
}

function OperationSummary({ result }: { result: AnalyticsOperationResult }) {
  return (
    <div className="grid gap-3 rounded-lg border border-ink-700 bg-ink-950/50 p-4 sm:grid-cols-4">
      <div>
        <p className="text-xs text-slate-500">Action</p>
        <p className="text-sm text-slate-200">{result.action}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Scope</p>
        <p className="text-sm text-slate-200">{result.scope}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Identities processed</p>
        <p className="text-sm text-slate-200">{result.identities_processed}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Records created</p>
        <p className="text-sm text-slate-200">{result.records_created}</p>
      </div>
    </div>
  );
}

export function IdentityRiskOverviewPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canReplay = user?.permissions.includes('analytics.replay') ?? false;
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [cursor, setCursor] = useState<string | null>(null);
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    enabled: !demoEnabled,
    queryKey: ['phase7', 'identity-risk-overview', filters, cursor],
    queryFn: () =>
      api.identityRiskOverview(tokens, {
        limit: 50,
        cursor,
        category: filters.category || undefined,
        status: filters.status || undefined,
      }),
  });

  const recalculateMutation = useMutation({
    mutationFn: () => api.recalculateRisk(tokens),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['phase7'] });
    },
  });

  const items = demoEnabled
    ? demoIdentityRiskProfiles.map((r) => ({
        identity_id: r.identityId,
        identity_name: r.identity,
        score: r.score,
        category:
          r.level === 'critical'
            ? 'Critical'
            : r.level === 'high'
              ? 'High'
              : r.level === 'medium'
                ? 'Elevated'
                : 'Low',
        status: 'observed',
        sufficiency: 'strong',
        top_indicators: r.suspiciousLogins
          ? ['suspicious_logins', 'privileged_access']
          : ['baseline'],
        data_class: 'demo',
        calculated_at: r.lastSeen,
      }))
    : (query.data?.items ?? []);
  const limitations = unique([
    ...(query.data?.limitations ?? []),
    ...(recalculateMutation.data?.limitations ?? []),
  ]);

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCursor(null);
    setFilters({
      category: draft.category.trim(),
      status: draft.status.trim(),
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
        title="Identity Risk Overview"
        description="Evidence-backed risk snapshots derived from stored identity, event, alert, and correlation records."
        actions={
          <>
            <Badge variant="neutral">API-backed</Badge>
            {canReplay ? (
              <Button
                type="button"
                size="sm"
                onClick={() => recalculateMutation.mutate()}
                disabled={recalculateMutation.isPending}
              >
                Recalculate all
              </Button>
            ) : null}
          </>
        }
      />

      {recalculateMutation.error ? (
        <ErrorState
          message={errorMessage(recalculateMutation.error)}
          onRetry={() => recalculateMutation.mutate()}
        />
      ) : null}
      {recalculateMutation.data ? <OperationSummary result={recalculateMutation.data} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>Filter risk snapshots</CardTitle>
          <CardDescription>
            Filters are sent to the analytics API and do not change stored risk results.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]"
            onSubmit={applyFilters}
          >
            <div className="space-y-2">
              <Label htmlFor="risk-category">Category</Label>
              <Input
                id="risk-category"
                value={draft.category}
                onChange={(event) => setDraft({ ...draft, category: event.target.value })}
                placeholder="Elevated"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="risk-status">Status</Label>
              <Input
                id="risk-status"
                value={draft.status}
                onChange={(event) => setDraft({ ...draft, status: event.target.value })}
                placeholder="observed"
              />
            </div>
            <Button type="submit" size="sm" className="self-end" disabled={query.isFetching}>
              Apply filters
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="self-end"
              onClick={resetFilters}
            >
              Reset
            </Button>
          </form>
        </CardContent>
      </Card>

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Ranked identities</CardTitle>
            <CardDescription>
              Scores are calculations over retained evidence, not analyst conclusions.
            </CardDescription>
          </div>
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
              title="No risk snapshots returned"
              reason="Risk snapshots appear after stored records have been evaluated by the analytics API."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Identity</TableHead>
                  <TableHead>Score</TableHead>
                  <TableHead>Category</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Sufficiency</TableHead>
                  <TableHead>Data class</TableHead>
                  <TableHead>Calculated</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((item) => (
                  <TableRow key={item.identity_id}>
                    <TableCell>
                      <Link
                        to={`/identities/${item.identity_id}/investigation`}
                        className="font-medium text-accent-300 hover:underline"
                      >
                        {item.identity_name}
                      </Link>
                      {item.top_indicators.length > 0 ? (
                        <div className="text-xs text-slate-500">
                          {item.top_indicators.join(', ')}
                        </div>
                      ) : null}
                    </TableCell>
                    <TableCell className="font-medium">{item.score}</TableCell>
                    <TableCell>
                      <Badge variant={categoryVariant(item.category)}>{item.category}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                    </TableCell>
                    <TableCell>{item.sufficiency}</TableCell>
                    <TableCell>
                      <Badge variant={item.data_class === 'lab_live' ? 'success' : 'warning'}>
                        {item.data_class}
                      </Badge>
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(item.calculated_at)}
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
          <CardDescription>
            Constraints reported by the analytics API for this view.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {limitations.length === 0 ? (
            <p className="text-sm text-slate-500">No limitations were returned.</p>
          ) : (
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
              {limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  );
}
