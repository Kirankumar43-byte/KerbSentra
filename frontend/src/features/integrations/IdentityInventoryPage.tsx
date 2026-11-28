import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { PageHeader } from '@/components/common/PageHeader';
import { DemoBanner } from '@/components/common/DemoBanner';
import { useDemoMode } from '@/features/demo/demoModeContext';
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

export function IdentityInventoryPage() {
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const [source, setSource] = useState('');
  const [kind, setKind] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    enabled: !demoEnabled,
    queryKey: ['phase6', 'identities', source, kind, cursor],
    queryFn: () =>
      api.identities(tokens, {
        limit: 50,
        source: source || undefined,
        kind: kind || undefined,
        cursor,
      }),
  });
  const demoItems = demoEnabled
    ? [
        {
          id: 'demo-id-001',
          normalized_name: 'svc-backup@northwind.lab',
          kind: 'service_account',
          source: 'directory',
          privilege_tier: 'high',
          observation_count: 14,
          last_seen_at: '2026-11-26T12:18:00Z',
        },
        {
          id: 'demo-id-002',
          normalized_name: 'a.morgan@northwind.lab',
          kind: 'user',
          source: 'directory',
          privilege_tier: 'standard',
          observation_count: 7,
          last_seen_at: '2026-11-26T12:14:00Z',
        },
      ]
    : null;
  const items = (demoItems ?? query.data?.items ?? []) as Array<Record<string, unknown>>;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Identity Inventory"
        description="Directory-synchronized and event-derived identities returned by the identity API."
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

      <Card>
        <CardHeader>
          <CardTitle>Filter identities</CardTitle>
          <CardDescription>
            Filters are sent to the backend; no client-side identity data is invented.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
            onSubmit={(event) => {
              event.preventDefault();
              setCursor(null);
              void query.refetch();
            }}
          >
            <div className="space-y-2">
              <Label htmlFor="identity-source">Source</Label>
              <Input
                id="identity-source"
                value={source}
                onChange={(event) => setSource(event.target.value)}
                placeholder="active_directory"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="identity-kind">Kind</Label>
              <Input
                id="identity-kind"
                value={kind}
                onChange={(event) => setKind(event.target.value)}
                placeholder="privileged_user"
              />
            </div>
            <Button type="submit" className="self-end">
              Apply filters
            </Button>
          </form>

          {query.error ? (
            <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
          ) : null}

          {query.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : items.length === 0 ? (
            <UnavailableState
              title="No identities returned"
              reason="Sync the directory fixture or adjust filters to view identities."
            />
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Kind</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead>Data class</TableHead>
                    <TableHead>Last seen</TableHead>
                    <TableHead>Observations</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((item) => (
                    <TableRow
                      key={
                        typeof item['id'] === 'string' || typeof item['id'] === 'number'
                          ? String(item['id'])
                          : ''
                      }
                    >
                      <TableCell className="font-medium">
                        {typeof item['normalized_name'] === 'string' ||
                        typeof item['normalized_name'] === 'number'
                          ? String(item['normalized_name'])
                          : ''}
                      </TableCell>
                      <TableCell>
                        {typeof item['kind'] === 'string' || typeof item['kind'] === 'number'
                          ? String(item['kind'])
                          : ''}
                      </TableCell>
                      <TableCell>
                        {typeof item['source'] === 'string' || typeof item['source'] === 'number'
                          ? String(item['source'])
                          : ''}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            (typeof item['data_class'] === 'string' ||
                            typeof item['data_class'] === 'number'
                              ? String(item['data_class'])
                              : '') === 'lab_live'
                              ? 'success'
                              : 'warning'
                          }
                        >
                          {typeof item['data_class'] === 'string' ||
                          typeof item['data_class'] === 'number'
                            ? String(item['data_class'])
                            : ''}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp((item['last_seen_at'] as string | null) ?? null)}
                      </TableCell>
                      <TableCell>
                        {typeof item['observation_count'] === 'string' ||
                        typeof item['observation_count'] === 'number'
                          ? String(item['observation_count'])
                          : ''}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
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
    </>
  );
}
