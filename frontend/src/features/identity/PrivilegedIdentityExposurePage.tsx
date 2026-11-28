import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';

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
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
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

function statusVariant(status: string): 'success' | 'warning' {
  return status === 'verified' ? 'success' : 'warning';
}

function dataClassVariant(dataClass: string): 'success' | 'warning' {
  return dataClass === 'lab_live' ? 'success' : 'warning';
}

function evidenceText(items: readonly { type: string; id: string }[]): string {
  return items.map((item) => `${item.type}: ${item.id}`).join(', ') || '—';
}

export function PrivilegedIdentityExposurePage() {
  const { tokens } = useAuth();
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [cursor, setCursor] = useState<string | null>(null);
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    queryKey: ['phase7', 'privilege-exposure', verifiedOnly, cursor],
    queryFn: () =>
      api.privilegeExposure(tokens, {
        limit: 100,
        cursor,
        verified_only: verifiedOnly,
      }),
  });

  const items = query.data?.items ?? [];

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Privileged Identity Exposure"
        description="Privilege status and tier are shown only when supported by stored evidence; unsupported cases remain unknown."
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
          <CardTitle>Filter exposure</CardTitle>
          <CardDescription>
            The verified-only toggle is applied by the privilege exposure API.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <label className="flex items-center gap-2 text-sm text-slate-300">
            <Input
              id="verified-only"
              type="checkbox"
              checked={verifiedOnly}
              onChange={(event) => {
                setCursor(null);
                setVerifiedOnly(event.target.checked);
              }}
              className="h-4 w-4"
            />
            <Label htmlFor="verified-only" className="cursor-pointer">
              Verified privilege status only
            </Label>
          </label>
        </CardContent>
      </Card>

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Exposure list</CardTitle>
          <CardDescription>
            Record counts and calculation provenance for each exposed identity.
          </CardDescription>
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
              title="No privilege exposure returned"
              reason="No stored privilege observations matched the selected filter."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Identity</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Tier</TableHead>
                  <TableHead>Assessment</TableHead>
                  <TableHead>Risk</TableHead>
                  <TableHead>Evidence counts</TableHead>
                  <TableHead>Data class</TableHead>
                  <TableHead>Method</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((item) => (
                  <TableRow key={item.identity_id}>
                    <TableCell className="font-medium">{item.identity_name ?? '—'}</TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(item.privilege_status)}>
                        {item.privilege_status}
                      </Badge>
                    </TableCell>
                    <TableCell>{item.privilege_tier ?? '—'}</TableCell>
                    <TableCell className="text-xs text-slate-400">{item.assessment}</TableCell>
                    <TableCell>
                      {item.risk_score ?? '—'}
                      {item.risk_category ? (
                        <Badge variant={categoryVariant(item.risk_category)} className="ml-2">
                          {item.risk_category}
                        </Badge>
                      ) : null}
                    </TableCell>
                    <TableCell className="text-xs">
                      <div>{item.privilege_basis.length} privilege refs</div>
                      <div className="text-slate-500">
                        {item.related_asset_ids.length} assets · {item.related_event_ids.length}{' '}
                        events · {item.related_alert_ids.length} alerts
                      </div>
                      <div className="font-mono text-slate-500">
                        {evidenceText(item.privilege_basis)}
                      </div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={dataClassVariant(item.data_class)}>{item.data_class}</Badge>
                    </TableCell>
                    <TableCell className="text-xs">{item.method_version}</TableCell>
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
          <CardDescription>Constraints reported by the privilege exposure API.</CardDescription>
        </CardHeader>
        <CardContent>
          {(query.data?.limitations.length ?? 0) === 0 ? (
            <p className="text-sm text-slate-500">No limitations were returned.</p>
          ) : (
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
              {query.data?.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  );
}
