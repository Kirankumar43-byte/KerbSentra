import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useAuth } from '@/hooks/useAuth';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

export function DirectorySyncPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canSync = Boolean(user?.permissions.includes('integrations.sync'));
  const { enabled: demoEnabled } = useDemoMode();
  const statusesQuery = useQuery({
    queryKey: ['phase6', 'integrations', 'status'],
    queryFn: () => api.integrationStatuses(tokens),
  });
  const sync = useMutation({
    mutationFn: () => api.syncIntegration(tokens, { kind: 'directory' }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['phase6', 'integrations', 'status'] });
      void queryClient.invalidateQueries({ queryKey: ['phase6', 'identities'] });
      void queryClient.invalidateQueries({ queryKey: ['phase6', 'assets'] });
    },
  });
  const directory = statusesQuery.data?.items.find((item) => item.kind === 'directory');

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Directory Sync"
        description="Reconcile the labeled directory fixture into the identity and asset inventory through the backend API."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void statusesQuery.refetch()}
            disabled={statusesQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh status
          </Button>
        }
      />

      {statusesQuery.error ? (
        <ErrorState
          message={errorMessage(statusesQuery.error)}
          onRetry={() => void statusesQuery.refetch()}
        />
      ) : null}
      {sync.error ? <ErrorState message={errorMessage(sync.error)} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>Directory connector</CardTitle>
          <CardDescription>
            {directory
              ? `Mode: ${directory.mode}. Last sync: ${directory.last_sync_at ?? 'Never'}.`
              : 'Waiting for integration status from the API.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {statusesQuery.isPending ? (
            <Skeleton className="h-20 w-full" />
          ) : !directory ? (
            <UnavailableState
              title="Directory connector unavailable"
              reason="The API did not return a directory integration row."
            />
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={directory.mode === 'fixture' ? 'warning' : 'neutral'}>
                  {directory.mode}
                </Badge>
                <Badge variant={sync.data ? 'success' : 'neutral'}>
                  {sync.data?.status ?? directory.status}
                </Badge>
              </div>
              <Button
                type="button"
                disabled={!canSync || sync.isPending}
                onClick={() => sync.mutate()}
              >
                Sync directory fixture
              </Button>
              {sync.data ? (
                <p className="text-sm text-slate-300">
                  Created {String(sync.data.counts.identities_created ?? 0)} identities and{' '}
                  {String(sync.data.counts.assets_created ?? 0)} assets; updated{' '}
                  {String(sync.data.counts.identities_updated ?? 0)} identities and{' '}
                  {String(sync.data.counts.assets_updated ?? 0)} assets.
                </p>
              ) : null}
            </>
          )}
          <ul className="list-disc space-y-1 pl-5 text-xs text-slate-400">
            {(statusesQuery.data?.limitations ?? []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </>
  );
}
