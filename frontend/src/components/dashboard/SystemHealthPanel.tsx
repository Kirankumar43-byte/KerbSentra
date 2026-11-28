import { Activity, CheckCircle2, CircleAlert, Database } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type { HealthResponse, ReadyResponse } from '@/types/api';

interface SystemHealthPanelProps {
  health?: HealthResponse;
  ready?: ReadyResponse;
  isLoading: boolean;
  error?: unknown;
  demoEnabled: boolean;
}

function statusMessage(error: unknown, isLoading: boolean): string {
  if (isLoading) return 'Checking API';
  if (error) return 'API unavailable';
  return 'API reachable';
}

export function SystemHealthPanel({
  health,
  ready,
  isLoading,
  error,
  demoEnabled,
}: SystemHealthPanelProps) {
  const checks = Object.entries(ready?.checks ?? {}).slice(0, 3);

  return (
    <Card className="panel-surface">
      <CardHeader>
        <CardTitle>System health</CardTitle>
        <CardDescription>
          Public health and readiness probes from the API. Synthetic console data is separate and
          always labeled.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-ink-700/70 bg-ink-950/30 p-3">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              Health probe
            </div>
            <p className="pt-2 font-mono text-sm text-slate-200">
              {health?.status ?? statusMessage(error, isLoading)}
            </p>
            {health ? <p className="pt-1 text-[11px] text-slate-500">v{health.version}</p> : null}
          </div>
          <div className="rounded-lg border border-ink-700/70 bg-ink-950/30 p-3">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              Ready probe
            </div>
            <p className="pt-2 font-mono text-sm text-slate-200">
              {ready?.status ?? statusMessage(error, isLoading)}
            </p>
            <p className="pt-1 text-[11px] text-slate-500">
              {checks.length
                ? `${checks.length} check${checks.length === 1 ? '' : 's'} reported`
                : 'No checks reported'}
            </p>
          </div>
          <div className="rounded-lg border border-ink-700/70 bg-ink-950/30 p-3">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Database className="h-3.5 w-3.5" aria-hidden="true" />
              Console data
            </div>
            <p className="pt-2 font-mono text-sm text-slate-200">
              {demoEnabled ? 'Synthetic' : 'API records'}
            </p>
            <p className="pt-1 text-[11px] text-slate-500">
              {demoEnabled ? 'Frontend-only fixtures' : 'From authenticated endpoints'}
            </p>
          </div>
        </div>
        {error ? (
          <p className="flex items-center gap-2 text-xs text-red-300">
            <CircleAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Health probes could not be read. Console metrics are not inferred from this failure.
          </p>
        ) : null}
        {checks.length ? (
          <div className="flex flex-wrap gap-2">
            {checks.map(([name, value]) => (
              <Badge key={name} variant="neutral" className="font-mono text-[10px]">
                {name}: {value}
              </Badge>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
