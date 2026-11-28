import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState, type FormEvent } from 'react';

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
import { demoThreatIntelIndicators } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { IntelEnrichResponse, IntelIndicatorQuery, IntelIndicatorType } from '@/types/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function formatConfidence(value: number | null): string {
  return value === null ? '—' : `${Math.round(value * 100)}%`;
}

export function ThreatIntelPage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const queryClient = useQueryClient();
  const permissions = user?.permissions ?? [];
  const canRead = permissions.includes('intel.read');
  const canWrite = permissions.includes('intel.write');

  const [indicatorType, setIndicatorType] = useState<IntelIndicatorType>('ip');
  const [value, setValue] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [selectedIndicatorId, setSelectedIndicatorId] = useState<string | null>(null);
  const [enrichmentResult, setEnrichmentResult] = useState<IntelEnrichResponse | null>(null);

  const statusQuery = useQuery({
    queryKey: ['phase10', 'intel', 'status'],
    queryFn: () => api.intelStatus(tokens),
    enabled: canRead && !demoEnabled,
  });
  const indicatorsQuery = useQuery({
    queryKey: ['phase10', 'intel', 'indicators'],
    queryFn: () => api.intelIndicators(tokens, { limit: 100 } satisfies IntelIndicatorQuery),
    enabled: canRead && !demoEnabled,
  });
  const detailQuery = useQuery({
    queryKey: ['phase10', 'intel', 'indicator', selectedIndicatorId],
    queryFn: () => api.intelIndicatorDetail(tokens, selectedIndicatorId ?? ''),
    enabled: canRead && !demoEnabled && Boolean(selectedIndicatorId),
  });

  const enrich = useMutation({
    mutationFn: () =>
      api.enrichIndicator(tokens, { indicator_type: indicatorType, value: value.trim() }),
    onSuccess: (result) => {
      setFormError(null);
      setEnrichmentResult(result);
      void queryClient.invalidateQueries({ queryKey: ['phase10', 'intel', 'indicators'] });
    },
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!value.trim()) {
      setFormError('Enter an indicator value.');
      return;
    }
    if (!statusQuery.data?.configured) {
      setFormError('No threat-intelligence provider is configured.');
      return;
    }
    enrich.mutate();
  };

  const status = demoEnabled
    ? {
        configured: false,
        provider_state: 'not_configured',
        provider: 'none',
        cache_ttl_seconds: 0,
        max_indicators: 0,
        limitations: [
          'Synthetic demo indicators shown. No live threat intelligence provider configured.',
        ],
      }
    : statusQuery.data;
  const indicators = demoEnabled
    ? demoThreatIntelIndicators.map((i) => ({
        id: i.id,
        indicator_type: i.indicator_type,
        indicator_value: i.indicator_value,
        confidence: i.confidence === 'high' ? 0.9 : 0.6,
        source: i.source,
        last_seen_at: i.last_seen_at,
        data_class: i.data_class,
      }))
    : (indicatorsQuery.data?.items ?? []);
  const limitations = Array.from(
    new Set([
      ...(status?.limitations ?? []),
      ...(indicatorsQuery.data?.limitations ?? []),
      ...(enrichmentResult?.limitations ?? []),
      ...(detailQuery.data?.limitations ?? []),
    ]),
  );
  const queryError =
    statusQuery.error ?? indicatorsQuery.error ?? detailQuery.error ?? enrich.error;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Threat intelligence"
        description="Optional provider-backed enrichment over validated indicators. With no provider configured, no indicator or reputation row is created and no reputation is inferred."
        actions={
          <div className="flex flex-wrap gap-2">
            <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
              {demoEnabled ? 'Demo data' : 'API-backed'}
            </Badge>
            <Badge variant="warning">Untrusted provider attribution</Badge>
          </div>
        }
      />

      {!canRead ? (
        <UnavailableState
          title="Threat intelligence unavailable"
          reason="This view requires intel.read permission."
        />
      ) : (
        <>
          {queryError ? (
            <ErrorState
              message={errorMessage(queryError)}
              onRetry={() => {
                void statusQuery.refetch();
                void indicatorsQuery.refetch();
              }}
            />
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Provider status</CardTitle>
              <CardDescription>
                Non-secret configuration state returned by the intel API.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!demoEnabled && statusQuery.isPending ? (
                <Skeleton className="h-16 w-full" />
              ) : !status ? (
                <UnavailableState
                  title="Provider status unavailable"
                  reason="The intel status endpoint did not return a result."
                />
              ) : (
                <div className="flex flex-wrap items-center gap-3">
                  <Badge variant={status.configured ? 'success' : 'warning'}>
                    {demoEnabled
                      ? 'demo_indicators_only'
                      : String((status as { provider_state?: string }).provider_state ?? 'unknown')}
                  </Badge>
                  <span className="text-sm text-slate-300">
                    Provider:{' '}
                    {demoEnabled
                      ? 'none (demo)'
                      : String((status as { provider?: string }).provider ?? 'none')}
                  </span>
                  {!demoEnabled ? (
                    <span className="text-xs text-slate-500">
                      Cache TTL: {status.cache_ttl_seconds}s � Max indicators:{' '}
                      {status.max_indicators}
                    </span>
                  ) : null}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Enrich indicator</CardTitle>
              <CardDescription>
                Indicator values are validated before a provider call and never become provider
                URLs. Reputation and attribution below are untrusted provider assertions, not
                verified facts.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {status && !status.configured ? (
                <UnavailableState
                  title="No provider configured"
                  reason="Enrichment is disabled. Configure THREAT_INTEL_PROVIDER with an operator-approved provider before use."
                />
              ) : null}
              {!canWrite ? (
                <UnavailableState
                  title="Enrichment unavailable"
                  reason="Enrichment requires intel.write permission."
                />
              ) : null}
              <form className="grid gap-4 sm:grid-cols-[160px_1fr_auto]" onSubmit={submit}>
                <div className="space-y-2">
                  <Label htmlFor="intel-indicator-type">Indicator type</Label>
                  <select
                    id="intel-indicator-type"
                    className="h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-200"
                    value={indicatorType}
                    onChange={(event) => setIndicatorType(event.target.value as IntelIndicatorType)}
                  >
                    <option value="ip">ip</option>
                    <option value="domain">domain</option>
                    <option value="sha256">sha256</option>
                  </select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="intel-indicator-value">Indicator value</Label>
                  <Input
                    id="intel-indicator-value"
                    value={value}
                    onChange={(event) => setValue(event.target.value)}
                    placeholder="198.51.100.10"
                    autoComplete="off"
                  />
                </div>
                <div className="flex items-end">
                  <Button
                    type="submit"
                    disabled={!canWrite || !status?.configured || enrich.isPending}
                  >
                    Enrich indicator
                  </Button>
                </div>
              </form>
              {formError ? <p className="pt-3 text-sm text-red-300">{formError}</p> : null}
              {enrichmentResult ? (
                <div className="mt-4 space-y-3">
                  <Badge variant={enrichmentResult.status === 'ok' ? 'success' : 'warning'}>
                    {enrichmentResult.status}
                  </Badge>
                  {enrichmentResult.indicator ? (
                    <p className="text-sm text-slate-300">
                      {enrichmentResult.indicator.indicator_type} ·{' '}
                      {enrichmentResult.indicator.value} · {enrichmentResult.indicator.data_class}
                    </p>
                  ) : (
                    <p className="text-sm text-slate-400">
                      No indicator was stored for this result.
                    </p>
                  )}
                  {enrichmentResult.enrichments.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border border-ink-700 bg-ink-950/60 p-4 text-sm text-slate-300"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="neutral">{item.status}</Badge>
                        <span>{item.provider}</span>
                        <span>Confidence {formatConfidence(item.confidence)}</span>
                      </div>
                      <p className="pt-2 text-xs text-slate-500">
                        Fetched {formatTimestamp(item.fetched_at)} · Expires{' '}
                        {formatTimestamp(item.expires_at)}
                      </p>
                      {item.reputation ? (
                        <p className="pt-1 text-xs text-slate-400">Reputation: {item.reputation}</p>
                      ) : null}
                      {item.attribution ? (
                        <p className="pt-1 text-xs text-slate-400">
                          Attribution: {item.attribution}
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex-row items-center justify-between space-y-0">
                <div>
                  <CardTitle>Stored indicators</CardTitle>
                  <CardDescription>
                    Active enrichments are shown in the detail view only.
                  </CardDescription>
                </div>
                {!demoEnabled ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void indicatorsQuery.refetch()}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Refresh
                  </Button>
                ) : null}
              </CardHeader>
              <CardContent>
                {!demoEnabled && indicatorsQuery.isPending ? (
                  <Skeleton className="h-32 w-full" />
                ) : indicators.length === 0 ? (
                  <UnavailableState
                    title="No indicators stored"
                    reason="No enrichment has created a stored indicator yet."
                  />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Type</TableHead>
                        <TableHead>Value</TableHead>
                        <TableHead>First seen</TableHead>
                        <TableHead>Detail</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {indicators.map((indicator) => (
                        <TableRow key={indicator.id}>
                          <TableCell>{indicator.indicator_type}</TableCell>
                          <TableCell className="font-mono text-xs">
                            {String(
                              (indicator as unknown as { value?: string; indicator_value?: string })
                                .value ??
                                (
                                  indicator as unknown as {
                                    value?: string;
                                    indicator_value?: string;
                                  }
                                ).indicator_value ??
                                '',
                            )}
                          </TableCell>
                          <TableCell className="text-xs">
                            {formatTimestamp(
                              String(
                                (
                                  indicator as unknown as {
                                    first_seen_at?: string;
                                    last_seen_at?: string;
                                  }
                                ).first_seen_at ??
                                  (
                                    indicator as unknown as {
                                      first_seen_at?: string;
                                      last_seen_at?: string;
                                    }
                                  ).last_seen_at ??
                                  '',
                              ),
                            )}
                          </TableCell>
                          <TableCell>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => setSelectedIndicatorId(indicator.id)}
                            >
                              View
                            </Button>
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
                <CardTitle>Indicator detail</CardTitle>
                <CardDescription>
                  Only unexpired enrichments are returned as active reputation.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {!selectedIndicatorId ? (
                  <UnavailableState
                    title="No indicator selected"
                    reason="Choose a stored indicator to inspect active enrichments."
                  />
                ) : detailQuery.isPending ? (
                  <Skeleton className="h-32 w-full" />
                ) : !detailQuery.data ? (
                  <UnavailableState
                    title="Indicator detail unavailable"
                    reason="The selected indicator could not be loaded."
                  />
                ) : detailQuery.data.enrichments.length === 0 ? (
                  <UnavailableState
                    title="No active enrichments"
                    reason="This indicator has no unexpired provider enrichment."
                  />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Provider</TableHead>
                        <TableHead>Reputation (untrusted)</TableHead>
                        <TableHead>Confidence</TableHead>
                        <TableHead>Expires</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {detailQuery.data.enrichments.map((item) => (
                        <TableRow key={item.id}>
                          <TableCell>{item.provider}</TableCell>
                          <TableCell>{item.reputation ?? '—'}</TableCell>
                          <TableCell>{formatConfidence(item.confidence)}</TableCell>
                          <TableCell className="text-xs">
                            {formatTimestamp(item.expires_at)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Limitations</CardTitle>
              <CardDescription>
                Provider and API constraints returned with these responses.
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
      )}
    </>
  );
}
