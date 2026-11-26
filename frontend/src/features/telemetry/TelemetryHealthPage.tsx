import { useQuery } from '@tanstack/react-query';
import { Activity, RefreshCw, ShieldAlert } from 'lucide-react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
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

function formatSeconds(value: number | null): string {
  return value === null ? '—' : `${value.toFixed(3)}s`;
}

function statusVariant(status: string): 'success' | 'warning' | 'neutral' {
  if (status === 'active') {
    return 'success';
  }
  return status === 'degraded' ? 'warning' : 'neutral';
}

function gapVariant(gapType: string): 'danger' | 'warning' | 'neutral' {
  if (gapType === 'stale' || gapType === 'degraded') {
    return 'danger';
  }
  return gapType === 'no_data' ? 'warning' : 'neutral';
}

export function TelemetryHealthPage() {
  const { tokens } = useAuth();
  const healthQuery = useQuery({
    queryKey: ['telemetry', 'health'],
    queryFn: () => api.telemetryHealth(tokens),
    refetchInterval: 30000,
  });
  const gapsQuery = useQuery({
    queryKey: ['telemetry', 'gaps'],
    queryFn: () => api.telemetryGaps(tokens),
    refetchInterval: 30000,
  });

  const errors = [healthQuery.error, gapsQuery.error].filter(Boolean);
  const isLoading = healthQuery.isPending || gapsQuery.isPending;
  const sources = healthQuery.data?.sources ?? [];
  const gaps = gapsQuery.data?.gaps ?? [];
  const limitations = Array.from(
    new Set([...(healthQuery.data?.limitations ?? []), ...(gapsQuery.data?.limitations ?? [])]),
  );

  const refetchAll = () => {
    void healthQuery.refetch();
    void gapsQuery.refetch();
  };

  return (
    <>
      <PageHeader
        title="Telemetry health"
        description="Intake status and coverage gaps from the implemented telemetry API. Source status reflects stored records, not agent liveness. Values refresh every 30 seconds."
        actions={
          <Button type="button" variant="outline" size="sm" onClick={refetchAll}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {errors.length > 0 ? (
        <ErrorState message={errorMessage(errors[0])} onRetry={refetchAll} />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-accent-400" />
            Search backend
          </CardTitle>
          <CardDescription>GET /api/v1/telemetry/health</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Badge variant="neutral">OpenSearch disabled</Badge>
          <p className="text-sm text-slate-400">{healthQuery.data?.search.detail ?? 'Loading…'}</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Source status</CardTitle>
          <CardDescription>
            Latest accepted intake snapshot for each registered source.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : sources.length === 0 ? (
            <UnavailableState
              title="No sources registered"
              reason="Sources appear after their first authenticated telemetry batch is accepted."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Source</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Class</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Last event</TableHead>
                  <TableHead>Lag</TableHead>
                  <TableHead>Skew</TableHead>
                  <TableHead>Received</TableHead>
                  <TableHead>Checked</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {sources.map((source) => (
                  <TableRow key={source.id}>
                    <TableCell className="font-medium">{source.source_name}</TableCell>
                    <TableCell>{source.source_type}</TableCell>
                    <TableCell>
                      <Badge variant={source.data_class === 'lab_live' ? 'success' : 'warning'}>
                        {source.data_class}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(source.status)}>{source.status}</Badge>
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(source.last_event_at)}
                    </TableCell>
                    <TableCell>{formatSeconds(source.lag_seconds)}</TableCell>
                    <TableCell>{formatSeconds(source.clock_skew_seconds)}</TableCell>
                    <TableCell>{source.events_received}</TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(source.checked_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-amber-400" />
            Coverage gaps
          </CardTitle>
          <CardDescription>GET /api/v1/telemetry/gaps</CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : gaps.length === 0 ? (
            <UnavailableState
              title="No gaps reported"
              reason="All supported source types have recent accepted intake records."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Gap</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Detail</TableHead>
                  <TableHead>Observed</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {gaps.map((gap, index) => (
                  <TableRow key={`${gap.gap_type}-${gap.source_name ?? index}`}>
                    <TableCell>
                      <Badge variant={gapVariant(gap.gap_type)}>{gap.gap_type}</Badge>
                    </TableCell>
                    <TableCell>{gap.source_name ?? '—'}</TableCell>
                    <TableCell>{gap.source_type}</TableCell>
                    <TableCell>{gap.detail}</TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(gap.observed_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Limitations</CardTitle>
          <CardDescription>Constraints reported by the API for this phase.</CardDescription>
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
