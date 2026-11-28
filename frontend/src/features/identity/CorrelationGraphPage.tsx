import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState } from 'react';

import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { ErrorState, UnavailableState } from '@/components/common/States';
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
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';
import type { AnalyticsOperationResult } from '@/types/api';

type BasisFilter = '' | 'observed' | 'inferred';

interface Point {
  x: number;
  y: number;
}

const nodeWidth = 132;
const nodeHeight = 44;
const cellWidth = 150;
const cellHeight = 88;

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string | null): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function truncate(value: string): string {
  return value.length > 18 ? `${value.slice(0, 17)}…` : value;
}

function basisVariant(basis: string): 'success' | 'warning' {
  return basis === 'observed' ? 'success' : 'warning';
}

function unique(values: string[]): string[] {
  return Array.from(new Set(values));
}

function OperationSummary({ result }: { result: AnalyticsOperationResult }) {
  return (
    <div className="grid gap-3 rounded-lg border border-ink-700 bg-ink-950/50 p-4 sm:grid-cols-4">
      <div>
        <p className="text-xs text-slate-500">Action</p>
        <p className="text-sm text-slate-200">{result.action}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Scope</p>
        <p className="text-sm text-slate-200">{result.scope}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Identities processed</p>
        <p className="text-sm text-slate-200">{result.identities_processed}</p>
      </div>
      <div>
        <p className="text-xs text-slate-500">Records created</p>
        <p className="text-sm text-slate-200">{result.records_created}</p>
      </div>
    </div>
  );
}

export function CorrelationGraphPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canReadGraph = user?.permissions.includes('graph.read') ?? false;
  const canReplay = user?.permissions.includes('analytics.replay') ?? false;
  const [basis, setBasis] = useState<BasisFilter>('');
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    queryKey: ['phase7', 'correlation-graph', basis],
    queryFn: () =>
      api.correlationGraph(tokens, {
        limit: 100,
        ...(basis ? { basis } : {}),
      }),
    enabled: canReadGraph,
  });

  const replayMutation = useMutation({
    mutationFn: () => api.replayCorrelations(tokens),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['phase7'] });
    },
  });

  const nodes = query.data?.nodes ?? [];
  const edges = query.data?.edges ?? [];
  const visibleEdges = basis ? edges.filter((edge) => edge.basis === basis) : edges;
  const limitations = unique([
    ...(query.data?.limitations ?? []),
    ...(replayMutation.data?.limitations ?? []),
  ]);

  const columns = Math.max(1, Math.ceil(Math.sqrt(nodes.length)));
  const rows = Math.max(1, Math.ceil(nodes.length / columns));
  const width = Math.max(720, columns * cellWidth);
  const height = Math.max(320, rows * cellHeight);
  const positions = new Map<string, Point>();
  nodes.forEach((node, index) => {
    positions.set(node.id, {
      x: 32 + (index % columns) * cellWidth,
      y: 36 + Math.floor(index / columns) * cellHeight,
    });
  });
  const lines = visibleEdges.flatMap((edge) => {
    const source = positions.get(edge.source);
    const target = positions.get(edge.target);
    if (!source || !target) {
      return [];
    }
    return [
      {
        edge,
        x1: source.x + nodeWidth / 2,
        y1: source.y + nodeHeight / 2,
        x2: target.x + nodeWidth / 2,
        y2: target.y + nodeHeight / 2,
      },
    ];
  });

  if (!canReadGraph) {
    return (
      <>
        <PageHeader
          title="Correlation Graph"
          description="Stored entity correlations projected as an evidence-backed graph."
        />
        <UnavailableState
          title="Graph unavailable"
          reason="The graph.read permission is required to view correlation edges and nodes."
        />
      </>
    );
  }

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Correlation Graph"
        description="Deterministic projection of stored correlations. Edge basis distinguishes observed links from inferred links."
        actions={
          <>
            <Badge variant="neutral">graph.read</Badge>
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
            {canReplay ? (
              <Button
                type="button"
                size="sm"
                onClick={() => replayMutation.mutate()}
                disabled={replayMutation.isPending}
              >
                Replay correlations
              </Button>
            ) : null}
          </>
        }
      />

      {replayMutation.error ? (
        <ErrorState
          message={errorMessage(replayMutation.error)}
          onRetry={() => replayMutation.mutate()}
        />
      ) : null}
      {replayMutation.data ? <OperationSummary result={replayMutation.data} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>Edge basis</CardTitle>
          <CardDescription>
            Filter the stored graph by the basis recorded with each edge.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {(
            [
              { value: '', label: 'All' },
              { value: 'observed', label: 'Observed' },
              { value: 'inferred', label: 'Inferred' },
            ] as const
          ).map((option) => (
            <Button
              key={option.value}
              type="button"
              size="sm"
              variant={basis === option.value ? 'default' : 'outline'}
              onClick={() => setBasis(option.value)}
            >
              {option.label}
            </Button>
          ))}
        </CardContent>
      </Card>

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Graph projection</CardTitle>
          <CardDescription>
            Node positions are derived from response order; no graph library is used.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {query.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-80 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : nodes.length === 0 && visibleEdges.length === 0 ? (
            <UnavailableState
              title="No graph records returned"
              reason="No stored correlation nodes or edges matched the selected basis."
            />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-ink-700 bg-ink-950/60">
              <svg
                role="img"
                aria-label="Correlation graph"
                viewBox={`0 0 ${width} ${height}`}
                width={width}
                height={height}
                className="block min-w-full"
              >
                {lines.map((line) => (
                  <line
                    key={line.edge.id}
                    x1={line.x1}
                    y1={line.y1}
                    x2={line.x2}
                    y2={line.y2}
                    stroke={
                      line.edge.basis === 'observed'
                        ? 'var(--graph-edge-observed)'
                        : 'var(--graph-edge-inferred)'
                    }
                    strokeWidth={line.edge.basis === 'observed' ? 2 : 1.5}
                    strokeDasharray={line.edge.basis === 'inferred' ? '6 4' : undefined}
                    opacity={0.8}
                  />
                ))}
                {nodes.map((node) => {
                  const point = positions.get(node.id);
                  if (!point) {
                    return null;
                  }
                  return (
                    <g key={node.id}>
                      <rect
                        x={point.x}
                        y={point.y}
                        width={nodeWidth}
                        height={nodeHeight}
                        rx={6}
                        fill="var(--graph-node-fill)"
                        stroke="var(--graph-node-stroke)"
                      />
                      <text
                        x={point.x + nodeWidth / 2}
                        y={point.y + nodeHeight / 2 + 4}
                        textAnchor="middle"
                        fill="var(--graph-node-text)"
                        fontSize={11}
                      >
                        {truncate(node.label)}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Edges</CardTitle>
          <CardDescription>
            Rule, basis, strength, evidence count, and window for each stored correlation edge.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {query.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : visibleEdges.length === 0 ? (
            <UnavailableState
              title="No edges returned"
              reason="No stored correlation edges matched the selected basis."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rule</TableHead>
                  <TableHead>Basis</TableHead>
                  <TableHead>Strength</TableHead>
                  <TableHead>Evidence count</TableHead>
                  <TableHead>Window</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {visibleEdges.map((edge) => (
                  <TableRow key={edge.id}>
                    <TableCell className="font-medium">
                      {edge.rule_id}
                      <div className="text-xs text-slate-500">{edge.label}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={basisVariant(edge.basis)}>{edge.basis}</Badge>
                    </TableCell>
                    <TableCell>{edge.strength}</TableCell>
                    <TableCell>{edge.evidence_count}</TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatTimestamp(edge.window_start)} to {formatTimestamp(edge.window_end)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Limitations</CardTitle>
          <CardDescription>
            Constraints reported by the correlation graph and replay APIs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {limitations.length === 0 ? (
            <p className="text-sm text-slate-500">No limitations were returned.</p>
          ) : (
            <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
              {limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  );
}
