import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';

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

export function CoveragePage() {
  const { tokens } = useAuth();

  const coverageQuery = useQuery({
    queryKey: ['detections', 'coverage'],
    queryFn: () => api.coverage(tokens),
  });

  const coverage = coverageQuery.data;

  return (
    <>
      <PageHeader
        title="Detection coverage"
        description="Catalog-wide counts derived from seeded rules, immutable versions, and synthetic fixtures. Coverage here means tested local detections, not production threat coverage."
        actions={<Badge variant="neutral">API-backed</Badge>}
      />

      {coverageQuery.error ? (
        <ErrorState
          message={errorMessage(coverageQuery.error)}
          onRetry={() => void coverageQuery.refetch()}
        />
      ) : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Catalog summary</CardTitle>
            <CardDescription>Counts returned by GET /api/v1/coverage.</CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void coverageQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          {coverageQuery.isPending ? (
            <div className="grid gap-3 sm:grid-cols-4">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
            </div>
          ) : !coverage ? (
            <UnavailableState
              title="Coverage unavailable"
              reason="Coverage requires rules.read permission and the detection catalog."
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-6">
              {[
                { label: 'Rules', value: coverage.rules },
                { label: 'Active rules', value: coverage.active_rules },
                { label: 'Enabled versions', value: coverage.enabled_versions },
                { label: 'Fixture tests', value: coverage.rule_tests },
                { label: 'Mapped rules', value: coverage.mapped_rules },
                { label: 'Unmapped rules', value: coverage.unmapped_rules },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-lg border border-ink-700 bg-ink-950/60 p-4"
                >
                  <p className="text-xs text-slate-500">{item.label}</p>
                  <p className="pt-1 text-2xl font-semibold text-slate-100">{item.value}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {coverage ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Severity distribution</CardTitle>
              <CardDescription>Enabled rule versions grouped by severity.</CardDescription>
            </CardHeader>
            <CardContent>
              {Object.keys(coverage.by_severity).length === 0 ? (
                <p className="text-xs text-slate-500">No severities reported.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Severity</TableHead>
                      <TableHead>Versions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {Object.entries(coverage.by_severity).map(([severity, count]) => (
                      <TableRow key={severity}>
                        <TableCell className="capitalize">{severity}</TableCell>
                        <TableCell>{count}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>ATT&amp;CK techniques</CardTitle>
              <CardDescription>Validated techniques referenced by mapped rules.</CardDescription>
            </CardHeader>
            <CardContent>
              {coverage.techniques.length === 0 ? (
                <p className="text-xs text-slate-500">No mapped techniques.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Name</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {coverage.techniques.map((technique) => (
                      <TableRow key={technique.id}>
                        <TableCell>{technique.id}</TableCell>
                        <TableCell>{technique.name}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      ) : null}

      {coverage ? (
        <Card>
          <CardHeader>
            <CardTitle>Limitations</CardTitle>
            <CardDescription>
              Explicit boundaries for interpreting this coverage view.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-300">
              {coverage.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}
    </>
  );
}
