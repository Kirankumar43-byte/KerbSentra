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
  if (status === 'observed' || status === 'verified') {
    return 'success';
  }
  return status === 'potential' || status === 'unknown' ? 'warning' : 'neutral';
}

function basisVariant(basis: string): 'success' | 'warning' {
  return basis === 'observed' ? 'success' : 'warning';
}

function severityVariant(severity: string | null): 'danger' | 'warning' | 'neutral' {
  if (severity === 'critical' || severity === 'high') {
    return 'danger';
  }
  return severity === 'medium' ? 'warning' : 'neutral';
}

function reliabilityVariant(reliability: string): 'success' | 'warning' | 'danger' {
  if (reliability === 'reliable') {
    return 'success';
  }
  return reliability === 'clock_skew' ? 'warning' : 'danger';
}

function unique(values: string[]): string[] {
  return Array.from(new Set(values));
}

export function IdentityInvestigationPage() {
  const { identityId } = useParams<{ identityId: string }>();
  const { tokens } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();

  const query = useQuery({
    queryKey: ['phase7', 'identity-investigation', identityId],
    queryFn: () => api.identityInvestigation(tokens, identityId ?? ''),
    enabled: Boolean(identityId),
  });

  if (!identityId) {
    return (
      <>
        <PageHeader
          title="Identity Investigation"
          description="Combined evidence-backed context for a stored identity."
        />
        <UnavailableState
          title="No identity selected"
          reason="Open an identity from the risk overview to inspect its investigation record."
        />
      </>
    );
  }

  const investigation = query.data;
  const risk = investigation?.risk;
  const limitations = unique([
    ...(investigation?.limitations ?? []),
    ...(investigation?.risk.limitations ?? []),
  ]);

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Identity Investigation"
        description="Stored risk, correlations, reconstructed timeline, statistical anomalies, and privilege evidence for one identity."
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
      ) : !investigation || !risk ? (
        <UnavailableState
          title="No investigation returned"
          reason="This identity has no stored investigation data available through the API."
        />
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>{investigation.identity_name}</CardTitle>
              <CardDescription>Risk summary from the current stored calculation.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
              <div>
                <p className="text-xs text-slate-500">Score</p>
                <p className="text-sm text-slate-200">{risk.current_score}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Category</p>
                <Badge variant={categoryVariant(risk.current_category)}>
                  {risk.current_category}
                </Badge>
              </div>
              <div>
                <p className="text-xs text-slate-500">Status</p>
                <Badge variant={statusVariant(risk.risk_status)}>{risk.risk_status}</Badge>
              </div>
              <div>
                <p className="text-xs text-slate-500">Sufficiency</p>
                <p className="text-sm text-slate-200">{risk.sufficiency}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Data source</p>
                <p className="text-sm text-slate-200">{risk.data_source}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Calculated</p>
                <p className="text-sm text-slate-200">{formatTimestamp(risk.last_calculated_at)}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Correlations</CardTitle>
              <CardDescription>
                Persisted links between stored records with explicit basis and evidence counts.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {investigation.correlations.length === 0 ? (
                <UnavailableState
                  title="No correlations returned"
                  reason="No stored correlation rows are linked to this identity."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Rule</TableHead>
                      <TableHead>Basis</TableHead>
                      <TableHead>Strength</TableHead>
                      <TableHead>Window</TableHead>
                      <TableHead>Evidence</TableHead>
                      <TableHead>Summary</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {investigation.correlations.map((correlation) => (
                      <TableRow key={correlation.id}>
                        <TableCell className="font-medium">
                          {correlation.rule_id}
                          <div className="text-xs text-slate-500">{correlation.rule_version}</div>
                        </TableCell>
                        <TableCell>
                          <Badge variant={basisVariant(correlation.basis)}>
                            {correlation.basis}
                          </Badge>
                        </TableCell>
                        <TableCell>{correlation.strength}</TableCell>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(correlation.window_start)} to{' '}
                          {formatTimestamp(correlation.window_end)}
                        </TableCell>
                        <TableCell>{correlation.evidence_count}</TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {correlation.summary}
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
              <CardTitle>Investigation timeline</CardTitle>
              <CardDescription>
                This is a reconstructed investigation sequence, not proven attack chain.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {investigation.timeline.length === 0 ? (
                <UnavailableState
                  title="No timeline entries returned"
                  reason="No source-backed entries were assembled for this identity."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Time</TableHead>
                      <TableHead>Identity</TableHead>
                      <TableHead>Asset</TableHead>
                      <TableHead>Event</TableHead>
                      <TableHead>Action</TableHead>
                      <TableHead>Severity</TableHead>
                      <TableHead>Correlations</TableHead>
                      <TableHead>Evidence</TableHead>
                      <TableHead>Reliability</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {investigation.timeline.map((entry) => (
                      <TableRow key={entry.source_event_id}>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(entry.display_occurred_at ?? entry.occurred_at)}
                        </TableCell>
                        <TableCell>{entry.identity_name ?? '—'}</TableCell>
                        <TableCell>{entry.asset_name ?? '—'}</TableCell>
                        <TableCell>
                          {entry.event_code}
                          <div className="text-xs text-slate-500">{entry.event_source}</div>
                        </TableCell>
                        <TableCell>{entry.action}</TableCell>
                        <TableCell>
                          {entry.severity ? (
                            <Badge variant={severityVariant(entry.severity)}>
                              {entry.severity}
                            </Badge>
                          ) : (
                            '—'
                          )}
                        </TableCell>
                        <TableCell>{entry.correlation_ids.length}</TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {entry.evidence_summary}
                          <div className="font-mono text-slate-500">{entry.source_event_id}</div>
                        </TableCell>
                        <TableCell>
                          <Badge variant={reliabilityVariant(entry.timestamp_reliability)}>
                            {entry.timestamp_reliability}
                          </Badge>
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
              <CardTitle>Statistical anomalies</CardTitle>
              <CardDescription>
                Baseline comparisons are statistical observations with explicit methods and
                sufficiency.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {investigation.anomalies.length === 0 ? (
                <UnavailableState
                  title="No statistical anomalies returned"
                  reason="No stored baseline comparison rows are linked to this identity."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Result</TableHead>
                      <TableHead>Feature</TableHead>
                      <TableHead>Method</TableHead>
                      <TableHead>Sufficiency</TableHead>
                      <TableHead>Window</TableHead>
                      <TableHead>Reason</TableHead>
                      <TableHead>Evidence</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {investigation.anomalies.map((anomaly) => (
                      <TableRow key={anomaly.id}>
                        <TableCell>
                          <Badge variant="default">{anomaly.result_type}</Badge>
                        </TableCell>
                        <TableCell className="font-medium">{anomaly.feature}</TableCell>
                        <TableCell>
                          {anomaly.method}
                          <div className="text-xs text-slate-500">{anomaly.method_version}</div>
                        </TableCell>
                        <TableCell>{anomaly.sufficiency}</TableCell>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(anomaly.analysis_start)} to{' '}
                          {formatTimestamp(anomaly.analysis_end)}
                        </TableCell>
                        <TableCell className="text-xs text-slate-400">{anomaly.reason}</TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {evidenceText(anomaly.evidence)}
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
              <CardTitle>Privilege exposure</CardTitle>
              <CardDescription>
                Privilege status is verified only when supported by stored evidence.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div>
                <p className="text-xs text-slate-500">Status</p>
                <Badge variant={statusVariant(investigation.privilege.privilege_status)}>
                  {investigation.privilege.privilege_status}
                </Badge>
              </div>
              <div>
                <p className="text-xs text-slate-500">Tier</p>
                <p className="text-sm text-slate-200">
                  {investigation.privilege.privilege_tier ?? '—'}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Assessment</p>
                <p className="text-sm text-slate-200">{investigation.privilege.assessment}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Risk</p>
                <p className="text-sm text-slate-200">
                  {investigation.privilege.risk_score ?? '—'}
                  {investigation.privilege.risk_category ? (
                    <Badge
                      variant={categoryVariant(investigation.privilege.risk_category)}
                      className="ml-2"
                    >
                      {investigation.privilege.risk_category}
                    </Badge>
                  ) : null}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Privilege evidence</p>
                <p className="text-sm text-slate-200">
                  {investigation.privilege.privilege_basis.length}
                </p>
                <p className="text-xs text-slate-500">
                  {evidenceText(investigation.privilege.privilege_basis)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Related records</p>
                <p className="text-sm text-slate-200">
                  {investigation.privilege.related_asset_ids.length} assets ·{' '}
                  {investigation.privilege.related_event_ids.length} events ·{' '}
                  {investigation.privilege.related_alert_ids.length} alerts
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Method version</p>
                <p className="text-sm text-slate-200">{investigation.privilege.method_version}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Data class</p>
                <Badge
                  variant={
                    investigation.privilege.data_class === 'lab_live' ? 'success' : 'warning'
                  }
                >
                  {investigation.privilege.data_class}
                </Badge>
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Evidence references</CardTitle>
                <CardDescription>
                  Record IDs supporting the current risk calculation.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {risk.evidence.length === 0 ? (
                  <UnavailableState
                    title="No evidence references returned"
                    reason="This calculation did not retain evidence references."
                  />
                ) : (
                  <ul className="space-y-2">
                    {risk.evidence.map((evidence) => (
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
                <CardDescription>Constraints reported by the investigation API.</CardDescription>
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
          </div>
        </div>
      )}
    </>
  );
}
