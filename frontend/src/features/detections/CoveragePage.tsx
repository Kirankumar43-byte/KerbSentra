import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';

import { DemoBanner } from '@/components/common/DemoBanner';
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
import { demoCoverage } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

interface CoverageShape {
  summary?: Record<string, unknown>;
  limitations?: string[];
  techniques?: { id: string; name: string }[];
  mitre_matrix?: { technique_id: string; technique_name: string; rule_count: number }[];
  rule_tests?: number;
}

export function CoveragePage() {
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const coverageQuery = useQuery({
    queryKey: ['detections', 'coverage'],
    queryFn: () => api.coverage(tokens),
    enabled: !demoEnabled,
  });

  const liveCoverage = coverageQuery.data as unknown;
  const coverage: CoverageShape | undefined = demoEnabled
    ? {
        summary: {
          rules: demoCoverage.total_rules,
          active_rules: demoCoverage.active_rules,
          techniques: demoCoverage.categories.length,
        },
        mitre_matrix: demoCoverage.categories.map((c) => ({
          technique_id: c.category,
          technique_name: `${c.category} (${c.coverage}% synthetic coverage)`,
          rule_count: c.rules,
        })),
        limitations: ['Synthetic demo coverage. No live detection efficacy is represented.'],
        rule_tests: 31,
      }
    : (liveCoverage as CoverageShape | undefined);
  const summary = coverage?.summary ?? {};
  const limitations = coverage?.limitations ?? [];
  const techniques = coverage?.techniques ?? [];

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Detection coverage"
        description="Catalog-wide counts derived from seeded rules, immutable versions, and synthetic fixtures. Coverage here means tested local detections, not production threat coverage."
        actions={
          <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
            {demoEnabled ? 'Demo data' : 'API-backed'}
          </Badge>
        }
      />

      {!demoEnabled && coverageQuery.error ? (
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
          {!demoEnabled ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void coverageQuery.refetch()}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          ) : null}
        </CardHeader>
        <CardContent>
          {!demoEnabled && coverageQuery.isPending ? (
            <Skeleton className="h-24 w-full" />
          ) : !coverage ? (
            <UnavailableState
              title="No coverage returned"
              reason="Coverage requires stored rules and rule versions."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(summary).map(([key, value]) => (
                <div key={key} className="rounded-lg border border-ink-700/70 bg-ink-950/30 p-4">
                  <p className="text-xs tracking-wide text-slate-500 uppercase">
                    {key.replace(/_/g, ' ')}
                  </p>
                  <p className="mt-2 text-2xl font-semibold text-slate-100">{String(value)}</p>
                </div>
              ))}
              {coverage.rule_tests !== undefined ? (
                <div className="rounded-lg border border-ink-700/70 bg-ink-950/30 p-4">
                  <p className="text-xs tracking-wide text-slate-500 uppercase">rule tests</p>
                  <p className="mt-2 text-2xl font-semibold text-slate-100">
                    {String(coverage.rule_tests)}
                  </p>
                </div>
              ) : null}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>ATT&amp;CK mapping</CardTitle>
          <CardDescription>
            Rule-to-technique mappings currently stored in the catalog.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!demoEnabled && coverageQuery.isPending ? (
            <Skeleton className="h-32 w-full" />
          ) : techniques.length > 0 ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Technique</TableHead>
                  <TableHead>Name</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {techniques.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell className="font-mono text-xs">{t.id}</TableCell>
                    <TableCell>{t.name}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (coverage?.mitre_matrix?.length ?? 0) === 0 ? (
            <UnavailableState
              title="No techniques mapped"
              reason="Technique mappings appear when rules include MITRE techniques."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Technique</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Rules</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(coverage?.mitre_matrix ?? []).map((row) => (
                  <TableRow key={row.technique_id}>
                    <TableCell className="font-mono text-xs">{row.technique_id}</TableCell>
                    <TableCell>{row.technique_name}</TableCell>
                    <TableCell>{row.rule_count}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {limitations.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Limitations</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
              {limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}
    </>
  );
}
