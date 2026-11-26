import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';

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

export function AssetInventoryPage() {
  const { tokens } = useAuth();
  const [source, setSource] = useState('');
  const [assetType, setAssetType] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ['phase6', 'assets', source, assetType, cursor],
    queryFn: () =>
      api.assets(tokens, {
        limit: 50,
        source: source || undefined,
        assetType: assetType || undefined,
        cursor,
      }),
  });
  const items = query.data?.items ?? [];

  return (
    <>
      <PageHeader
        title="Asset Inventory"
        description="Directory-synchronized and event-derived assets returned by the asset API."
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
          <CardTitle>Filter assets</CardTitle>
          <CardDescription>
            Filters are sent to the backend; no client-side asset data is invented.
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
              <Label htmlFor="asset-source">Source</Label>
              <Input
                id="asset-source"
                value={source}
                onChange={(event) => setSource(event.target.value)}
                placeholder="active_directory"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="asset-type">Asset type</Label>
              <Input
                id="asset-type"
                value={assetType}
                onChange={(event) => setAssetType(event.target.value)}
                placeholder="workstation"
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
              title="No assets returned"
              reason="Sync the directory fixture or adjust filters to view assets."
            />
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Hostname</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead>Data class</TableHead>
                    <TableHead>IP addresses</TableHead>
                    <TableHead>Last seen</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((item) => (
                    <TableRow key={item.id}>
                      <TableCell className="font-medium">
                        {item.hostname ?? item.normalized_name}
                      </TableCell>
                      <TableCell>{item.asset_type}</TableCell>
                      <TableCell>{item.source}</TableCell>
                      <TableCell>
                        <Badge variant={item.data_class === 'lab_live' ? 'success' : 'warning'}>
                          {item.data_class}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {item.ip_addresses.join(', ') || 'None'}
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp(item.last_seen_at)}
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
