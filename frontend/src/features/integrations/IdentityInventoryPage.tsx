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

export function IdentityInventoryPage() {
  const { tokens } = useAuth();
  const [source, setSource] = useState('');
  const [kind, setKind] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ['phase6', 'identities', source, kind, cursor],
    queryFn: () =>
      api.identities(tokens, {
        limit: 50,
        source: source || undefined,
        kind: kind || undefined,
        cursor,
      }),
  });
  const items = query.data?.items ?? [];

  return (
    <>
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
                    <TableRow key={item.id}>
                      <TableCell className="font-medium">{item.normalized_name}</TableCell>
                      <TableCell>{item.kind}</TableCell>
                      <TableCell>{item.source}</TableCell>
                      <TableCell>
                        <Badge variant={item.data_class === 'lab_live' ? 'success' : 'warning'}>
                          {item.data_class}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp(item.last_seen_at)}
                      </TableCell>
                      <TableCell>{item.observation_count}</TableCell>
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
