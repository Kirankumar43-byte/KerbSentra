import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useParams } from 'react-router-dom';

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

function evidenceText(items: readonly { type: string; id: string }[]): string {
  return items.map((item) => `${item.type}: ${item.id}`).join(', ') || '—';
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

function statusVariant(status: string): 'success' | 'warning' | 'neutral' {
  if (status === 'observed') {
    return 'success';
  }
  return status === 'potential' ? 'warning' : 'neutral';
}

export function IdentityRiskProfilePage() {
  const { identityId } = useParams<{ identityId: string }>();
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    queryKey: ['phase7', 'identity-risk-profile', identityId],
    queryFn: () => api.identityRiskProfile(tokens, identityId ?? ''),
    enabled: Boolean(identityId),
  });

  if (!identityId) {
    return (
      <>
        <PageHeader
          title="Identity Risk Profile"
          description="Risk calculation breakdown for a stored identity."
        />
        <UnavailableState
          title="No identity selected"
          reason="Open an identity from the risk overview to inspect its calculation and evidence."
        />
      </>
    );
  }

  const profile = query.data;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Identity Risk Profile"
        description="Calculation breakdown, history, and evidence references returned by the identity risk API."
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

      {query.error ? (
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      ) : null}

      {query.isPending ? (
        <Card>
          <CardContent className="space-y-2">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </CardContent>
        </Card>
      ) : !profile ? (
        <UnavailableState
          title="No risk profile returned"
          reason="This identity has no stored risk calculation available through the API."
        />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <Card>
              <CardHeader>
                <CardDescription>Score</CardDescription>
                <CardTitle>{profile.current_score}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader>
                <CardDescription>Category</CardDescription>
                <CardTitle>
                  <Badge variant={categoryVariant(profile.current_category)}>
                    {profile.current_category}
                  </Badge>
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader>
                <CardDescription>Status</CardDescription>
                <CardTitle>
                  <Badge variant={statusVariant(profile.risk_status)}>{profile.risk_status}</Badge>
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader>
                <CardDescription>Sufficiency</CardDescription>
                <CardTitle>{profile.sufficiency}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader>
                <CardDescription>Data source</CardDescription>
                <CardTitle className="text-sm">{profile.data_source}</CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>{profile.display_name}</CardTitle>
              <CardDescription>
                {profile.account_name} · {profile.identity_source} · {profile.privileged_status}{' '}
                privilege status
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div>
                <p className="text-xs text-slate-500">Related events</p>
                <p className="text-sm text-slate-200">{profile.related_event_count}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Related alerts</p>
                <p className="text-sm text-slate-200">{profile.related_alert_count}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Associated assets</p>
                <p className="text-sm text-slate-200">
                  {profile.associated_assets.join(', ') || '—'}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Activity observed</p>
                <p className="text-sm text-slate-200">
                  {formatTimestamp(profile.last_activity_at)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Calculation version</p>
                <p className="text-sm text-slate-200">{profile.calculation_version}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Configuration hash</p>
                <p className="font-mono text-xs text-slate-200">{profile.config_hash}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Last calculated</p>
                <p className="text-sm text-slate-200">
                  {formatTimestamp(profile.last_calculated_at)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Data class</p>
                <Badge variant={profile.data_class === 'lab_live' ? 'success' : 'warning'}>
                  {profile.data_class}
                </Badge>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Indicators</CardTitle>
              <CardDescription>
                Each contribution is tied to stored evidence and an observation kind.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {profile.indicators.length === 0 ? (
                <UnavailableState
                  title="No indicators returned"
                  reason="This calculation did not retain indicator rows."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Indicator</TableHead>
                      <TableHead>Observation</TableHead>
                      <TableHead>Contribution</TableHead>
                      <TableHead>Reason</TableHead>
                      <TableHead>Evidence</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {profile.indicators.map((indicator) => (
                      <TableRow key={indicator.key}>
                        <TableCell className="font-medium">{indicator.label}</TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              indicator.observation_kind === 'observed' ? 'success' : 'warning'
                            }
                          >
                            {indicator.observation_kind}
                          </Badge>
                        </TableCell>
                        <TableCell>{indicator.contribution}</TableCell>
                        <TableCell className="text-xs text-slate-400">{indicator.reason}</TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {evidenceText(indicator.evidence)}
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
              <CardTitle>Calculation history</CardTitle>
              <CardDescription>
                Immutable snapshots retained with calculation provenance.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {profile.history.length === 0 ? (
                <UnavailableState
                  title="No history returned"
                  reason="No prior risk snapshots are stored for this identity."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Calculated</TableHead>
                      <TableHead>Score</TableHead>
                      <TableHead>Category</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Sufficiency</TableHead>
                      <TableHead>Evidence</TableHead>
                      <TableHead>Factors</TableHead>
                      <TableHead>Config hash</TableHead>
                      <TableHead>Version</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {profile.history.map((snapshot) => (
                      <TableRow key={snapshot.id}>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(snapshot.calculated_at)}
                        </TableCell>
                        <TableCell>{snapshot.score}</TableCell>
                        <TableCell>
                          <Badge variant={categoryVariant(snapshot.category)}>
                            {snapshot.category}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Badge variant={statusVariant(snapshot.status)}>{snapshot.status}</Badge>
                        </TableCell>
                        <TableCell>{snapshot.sufficiency}</TableCell>
                        <TableCell>
                          {snapshot.evidence_count} · {formatTimestamp(snapshot.window_start)} to{' '}
                          {formatTimestamp(snapshot.window_end)}
                        </TableCell>
                        <TableCell className="text-xs">
                          {snapshot.indicators.length === 0 ? (
                            '—'
                          ) : (
                            <details>
                              <summary className="cursor-pointer">
                                {snapshot.indicators.length} factor
                                {snapshot.indicators.length === 1 ? '' : 's'}
                              </summary>
                              <ul className="mt-2 space-y-2">
                                {snapshot.indicators.map((indicator) => (
                                  <li key={indicator.key}>
                                    <p className="font-medium text-slate-300">
                                      {indicator.label} · +{indicator.contribution} ·{' '}
                                      {indicator.observation_kind}
                                    </p>
                                    <p className="text-slate-500">{indicator.reason}</p>
                                    <p className="text-slate-600">
                                      {indicator.evidence.length === 0
                                        ? 'No evidence references'
                                        : indicator.evidence
                                            .map((reference) => `${reference.type}:${reference.id}`)
                                            .join(', ')}
                                    </p>
                                  </li>
                                ))}
                              </ul>
                            </details>
                          )}
                        </TableCell>
                        <TableCell className="font-mono text-xs">{snapshot.config_hash}</TableCell>
                        <TableCell className="text-xs">{snapshot.calculation_version}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Evidence IDs</CardTitle>
                <CardDescription>
                  Record references supporting the current calculation.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {profile.evidence.length === 0 ? (
                  <UnavailableState
                    title="No evidence IDs returned"
                    reason="This calculation did not retain evidence references."
                  />
                ) : (
                  <ul className="space-y-2">
                    {profile.evidence.map((evidence) => (
                      <li
                        key={`${evidence.type}-${evidence.id}`}
                        className="flex items-center gap-2 text-xs"
                      >
                        <Badge variant="neutral">{evidence.type}</Badge>
                        <span className="font-mono text-slate-300">{evidence.id}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Limitations</CardTitle>
                <CardDescription>Constraints reported by the identity risk API.</CardDescription>
              </CardHeader>
              <CardContent>
                {profile.limitations.length === 0 ? (
                  <p className="text-sm text-slate-500">No limitations were returned.</p>
                ) : (
                  <ul className="list-disc space-y-2 pl-5 text-sm text-slate-400">
                    {profile.limitations.map((limitation) => (
                      <li key={limitation}>{limitation}</li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
