import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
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
import { demoWindowsEndpoints } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string | null): string {
  if (!value) {
    return 'Never';
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function WindowsEndpointsPage() {
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const query = useQuery({
    enabled: !demoEnabled,
    queryKey: ['phase6', 'windows-endpoints'],
    queryFn: () => api.windowsEndpoints(tokens),
  });
  const items = demoEnabled
    ? demoWindowsEndpoints.map((e) => ({
        asset_id: e.id,
        hostname: e.hostname,
        source: 'synthetic',
        data_class: 'demo',
        last_event_at: e.lastSeen,
        event_count: e.status === 'offline' ? 0 : 24,
        telemetry_status: e.telemetry,
      }))
    : (query.data?.items ?? []);

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Windows Endpoints"
        description="Windows assets and associated telemetry derived from backend inventory and normalized events."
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

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Endpoint inventory</CardTitle>
          <CardDescription>
            A blank telemetry status means no matching event source has reported health.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {query.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : items.length === 0 ? (
            <UnavailableState
              title="No Windows endpoints returned"
              reason="Sync the directory fixture or ingest labeled telemetry to populate this view."
            />
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Hostname</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead>Data class</TableHead>
                    <TableHead>Last event</TableHead>
                    <TableHead>Events</TableHead>
                    <TableHead>Telemetry</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((item) => (
                    <TableRow key={item.asset_id}>
                      <TableCell className="font-medium">{item.hostname}</TableCell>
                      <TableCell>{item.source}</TableCell>
                      <TableCell>
                        <Badge variant={item.data_class === 'lab_live' ? 'success' : 'warning'}>
                          {item.data_class}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp(item.last_event_at)}
                      </TableCell>
                      <TableCell>{item.event_count}</TableCell>
                      <TableCell>{item.telemetry_status ?? 'No health data'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
          <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-400">
            {(query.data?.limitations ?? []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </>
  );
}
