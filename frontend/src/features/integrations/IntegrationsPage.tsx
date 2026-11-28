import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';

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
import { demoIntegrations } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { IntegrationKind } from '@/types/api';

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

export function IntegrationsPage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const queryClient = useQueryClient();
  const [sourceName, setSourceName] = useState('fixture-wazuh-lab');
  const [resultMessage, setResultMessage] = useState<string | null>(null);
  const canWrite = Boolean(user?.permissions.includes('integrations.write'));
  const canSync = Boolean(user?.permissions.includes('integrations.sync'));
  const statusesQuery = useQuery({
    queryKey: ['phase6', 'integrations', 'status'],
    queryFn: () => api.integrationStatuses(tokens),
    enabled: !demoEnabled,
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase6', 'integrations', 'status'] });
    void queryClient.invalidateQueries({ queryKey: ['phase6', 'identities'] });
    void queryClient.invalidateQueries({ queryKey: ['phase6', 'assets'] });
  };

  const validate = useMutation({
    mutationFn: (kind: IntegrationKind) => api.validateIntegration(tokens, { kind }),
    onSuccess: (result) => {
      setResultMessage(`${result.kind} validation: ${result.status}.`);
      invalidate();
    },
  });
  const sync = useMutation({
    mutationFn: (kind: IntegrationKind) => api.syncIntegration(tokens, { kind }),
    onSuccess: (result) => {
      setResultMessage(`${result.kind} sync: ${result.status}.`);
      invalidate();
    },
  });
  const ingest = useMutation({
    mutationFn: () => api.ingestWazuhFixture(tokens, { source_name: sourceName }),
    onSuccess: (result) => {
      setResultMessage(
        `Fixture ingested: ${result.accepted} accepted, ${result.duplicate} duplicate, ${result.malformed} malformed.`,
      );
      invalidate();
    },
  });

  const mutationError = validate.error ?? sync.error ?? ingest.error;
  const items = demoEnabled
    ? demoIntegrations.map((i) => ({
        id: i.id,
        name: i.kind.replace(/_/g, ' '),
        kind: i.kind as IntegrationKind,
        mode: i.mode,
        status: i.status,
        last_sync_at: i.last_sync,
        validation_status: i.detail,
      }))
    : (statusesQuery.data?.items ?? []);

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Integrations"
        description="Backend-backed Wazuh and directory status. Fixture mode is clearly labeled and never proves a live connection."
        actions={
          <div className="flex gap-2">
            <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
              {demoEnabled ? 'Demo data' : 'API-backed'}
            </Badge>
            {!demoEnabled ? (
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
            ) : null}
          </div>
        }
      />

      {!demoEnabled && statusesQuery.error ? (
        <ErrorState
          message={errorMessage(statusesQuery.error)}
          onRetry={() => void statusesQuery.refetch()}
        />
      ) : null}
      {mutationError ? <ErrorState message={errorMessage(mutationError)} /> : null}
      {resultMessage ? (
        <p className="rounded-md border border-emerald-500/30 bg-emerald-500/5 p-3 text-sm text-emerald-200">
          {resultMessage}
        </p>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Connector status</CardTitle>
          <CardDescription>
            Status rows are returned by GET /api/v1/integrations/status and include the last
            validation, sync, success, and error timestamps.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!demoEnabled && statusesQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : items.length === 0 ? (
            <UnavailableState
              title="No integration status rows"
              reason="The API did not return any connector records."
            />
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Connector</TableHead>
                    <TableHead>Mode</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Last sync</TableHead>
                    <TableHead>Validation</TableHead>
                    <TableHead>Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((item) => (
                    <TableRow key={item.id}>
                      <TableCell className="font-medium">{item.name}</TableCell>
                      <TableCell>
                        <Badge variant={item.mode === 'fixture' ? 'warning' : 'neutral'}>
                          {item.mode}
                        </Badge>
                      </TableCell>
                      <TableCell>{item.status}</TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp(item.last_sync_at)}
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {item.validation_status ?? 'Not validated'}
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={demoEnabled || !canWrite || validate.isPending}
                            onClick={() => validate.mutate(item.kind)}
                          >
                            Validate
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={demoEnabled || !canSync || sync.isPending}
                            onClick={() => sync.mutate(item.kind)}
                          >
                            Sync
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Fixture ingestion</CardTitle>
          <CardDescription>
            Ingest the labeled synthetic Wazuh fixture through the authenticated operator API.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-2 sm:max-w-md">
            <Label htmlFor="fixture-source-name">Event source name</Label>
            <Input
              id="fixture-source-name"
              value={sourceName}
              onChange={(event) => setSourceName(event.target.value)}
            />
          </div>
          <Button
            type="button"
            disabled={!canSync || ingest.isPending || sourceName.trim().length === 0}
            onClick={() => ingest.mutate()}
          >
            Ingest synthetic fixture
          </Button>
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
