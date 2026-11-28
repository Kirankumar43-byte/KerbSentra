import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, RefreshCw, Server, XCircle } from 'lucide-react';

import { ErrorState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { useDemoMode } from '@/features/demo/demoModeContext';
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
import { api } from '@/services/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

export function SystemHealthPage() {
  const { enabled: demoEnabled } = useDemoMode();
  const healthQuery = useQuery({
    queryKey: ['system', 'health'],
    queryFn: () => api.health(),
    refetchInterval: 30000,
  });
  const readyQuery = useQuery({
    queryKey: ['system', 'ready'],
    queryFn: () => api.ready(),
    refetchInterval: 30000,
  });

  const errors = [healthQuery.error, readyQuery.error].filter(Boolean);
  const isLoading = healthQuery.isPending || readyQuery.isPending;
  const ready = readyQuery.data?.status === 'ready';
  const checks = Object.entries(readyQuery.data?.checks ?? {});

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="System health"
        description="Liveness and readiness responses from the KERBSENTRA API. Values refresh every 30 seconds."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              void healthQuery.refetch();
              void readyQuery.refetch();
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {errors.length > 0 ? (
        <ErrorState message={errorMessage(errors[0])} onRetry={() => void readyQuery.refetch()} />
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-4 w-4 text-accent-400" />
              API liveness
            </CardTitle>
            <CardDescription>GET /api/v1/health</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {healthQuery.isPending ? (
              <>
                <Skeleton className="h-6 w-32" />
                <Skeleton className="h-4 w-48" />
              </>
            ) : healthQuery.data ? (
              <>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                  <span className="text-lg font-semibold text-slate-100">
                    {healthQuery.data.status}
                  </span>
                </div>
                <p className="text-sm text-slate-400">
                  Service: <span className="text-slate-200">{healthQuery.data.service}</span>
                </p>
                <p className="text-sm text-slate-400">
                  Version: <span className="text-slate-200">{healthQuery.data.version}</span>
                </p>
              </>
            ) : (
              <p className="text-sm text-slate-500">No response recorded.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Readiness</CardTitle>
            <CardDescription>Summary of dependency checks reported by the API.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {readyQuery.isPending ? (
              <Skeleton className="h-6 w-40" />
            ) : readyQuery.data ? (
              <>
                <Badge variant={ready ? 'success' : 'danger'}>
                  {ready ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5" />
                  )}
                  {readyQuery.data.status.replace('_', ' ')}
                </Badge>
                <p className="text-sm text-slate-400">Dependency checks are listed below.</p>
              </>
            ) : (
              <p className="text-sm text-slate-500">No response recorded.</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Dependency checks</CardTitle>
          <CardDescription>Values returned by the readiness endpoint.</CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : checks.length === 0 ? (
            <p className="text-sm text-slate-500">No checks were returned.</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Check</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {checks.map(([name, value]) => (
                  <TableRow key={name}>
                    <TableCell className="font-medium">{name}</TableCell>
                    <TableCell>
                      <Badge variant={value === 'ok' || value === 'up' ? 'success' : 'warning'}>
                        {value}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </>
  );
}
