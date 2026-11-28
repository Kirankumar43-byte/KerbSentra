import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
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
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';
import type { FeedbackReviewDecision } from '@/types/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function categoryVariant(category: string): 'success' | 'warning' | 'danger' | 'neutral' {
  if (category === 'covered') {
    return 'success';
  }
  if (category === 'partial') {
    return 'warning';
  }
  if (category === 'missing_telemetry') {
    return 'danger';
  }
  return 'neutral';
}

export function DetectionWorkbenchPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const permissions = user?.permissions ?? [];
  const canReadRules = permissions.includes('rules.read');
  const canReadTelemetry = permissions.includes('telemetry.read');
  const canWriteRules = permissions.includes('rules.write');
  const canRead = canReadRules && canReadTelemetry;
  const { enabled: demoEnabled } = useDemoMode();

  const [decisions, setDecisions] = useState<Record<string, FeedbackReviewDecision>>({});
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);

  const workbenchQuery = useQuery({
    queryKey: ['phase10', 'detection-workbench'],
    queryFn: () => api.detectionWorkbench(tokens),
    enabled: canRead,
  });
  const reviewsQuery = useQuery({
    queryKey: ['phase10', 'feedback-reviews'],
    queryFn: () => api.feedbackReviews(tokens, { limit: 100 }),
    enabled: canReadRules,
  });

  const review = useMutation({
    mutationFn: ({
      feedbackId,
      decision,
      reason,
    }: {
      feedbackId: string;
      decision: FeedbackReviewDecision;
      reason: string | null;
    }) => api.reviewFeedback(tokens, feedbackId, { decision, reason }),
    onSuccess: () => {
      setFormError(null);
      void queryClient.invalidateQueries({ queryKey: ['phase10', 'detection-workbench'] });
      void queryClient.invalidateQueries({ queryKey: ['phase10', 'feedback-reviews'] });
    },
  });

  const workbench = workbenchQuery.data;
  const reviews = reviewsQuery.data?.items ?? [];
  const limitations = Array.from(
    new Set([...(workbench?.limitations ?? []), ...(reviewsQuery.data?.limitations ?? [])]),
  );
  const queryError = workbenchQuery.error ?? reviewsQuery.error ?? review.error;
  const categories = [
    { key: 'covered', label: 'Covered' },
    { key: 'partial', label: 'Partial' },
    { key: 'untested', label: 'Untested' },
    { key: 'missing_telemetry', label: 'Missing telemetry' },
  ];

  const submitReview = (event: FormEvent<HTMLFormElement>, feedbackId: string) => {
    event.preventDefault();
    const decision = decisions[feedbackId] ?? 'reviewed';
    if (!canWriteRules) {
      setFormError('Recording a review requires rules.write permission.');
      return;
    }
    review.mutate({ feedbackId, decision, reason: reasons[feedbackId]?.trim() || null });
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Detection workbench"
        description="Derived coverage, telemetry-gap context, and false-positive review state. Reviews record decisions and never mutate detection rules."
        actions={<Badge variant="neutral">API-backed</Badge>}
      />

      {!canRead ? (
        <UnavailableState
          title="Detection workbench unavailable"
          reason="This view requires rules.read and telemetry.read permissions."
        />
      ) : (
        <>
          {queryError ? (
            <ErrorState
              message={errorMessage(queryError)}
              onRetry={() => {
                void workbenchQuery.refetch();
                void reviewsQuery.refetch();
              }}
            />
          ) : null}

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Coverage categories</CardTitle>
                <CardDescription>
                  Derived from immutable rule versions, committed tests, and stored telemetry
                  health. Threat intelligence does not affect these categories.
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void workbenchQuery.refetch()}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </Button>
            </CardHeader>
            <CardContent>
              {workbenchQuery.isPending ? (
                <div className="grid gap-3 sm:grid-cols-4">
                  <Skeleton className="h-20 w-full" />
                  <Skeleton className="h-20 w-full" />
                  <Skeleton className="h-20 w-full" />
                  <Skeleton className="h-20 w-full" />
                </div>
              ) : !workbench ? (
                <UnavailableState
                  title="Workbench unavailable"
                  reason="The detection workbench endpoint did not return a result."
                />
              ) : (
                <div className="grid gap-3 sm:grid-cols-4">
                  {categories.map((category) => (
                    <div
                      key={category.key}
                      className="rounded-lg border border-ink-700 bg-ink-950/60 p-4"
                    >
                      <p className="text-xs text-slate-500">{category.label}</p>
                      <p className="pt-1 text-2xl font-semibold text-slate-100">
                        {workbench.coverage_categories[category.key] ?? 0}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {workbench ? (
            <div className="grid gap-6 xl:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Rule-level reasons</CardTitle>
                  <CardDescription>
                    Stable reason codes with stored record references.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {workbench.coverage_rules.length === 0 ? (
                    <UnavailableState
                      title="No rule coverage returned"
                      reason="No active rule versions were available for coverage derivation."
                    />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Rule</TableHead>
                          <TableHead>Category</TableHead>
                          <TableHead>Reason</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {workbench.coverage_rules.map((item) => (
                          <TableRow key={item.rule_id}>
                            <TableCell className="text-xs">{item.rule_key}</TableCell>
                            <TableCell>
                              <Badge variant={categoryVariant(item.category)}>
                                {item.category}
                              </Badge>
                            </TableCell>
                            <TableCell className="text-xs text-slate-400">
                              {item.reason_code}: {item.reason}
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
                  <CardTitle>Telemetry-gap context</CardTitle>
                  <CardDescription>
                    Source-level gaps joined to affected rule keys. Existing health semantics are
                    unchanged.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {workbench.telemetry_gaps.length === 0 ? (
                    <UnavailableState
                      title="No telemetry gaps"
                      reason="No required source type is absent, degraded, stale, or reporting no data."
                    />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Source</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead>Gap</TableHead>
                          <TableHead>Rules</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {workbench.telemetry_gaps.map((item, index) => (
                          <TableRow
                            key={`${item.source_type}-${item.source_id ?? 'missing'}-${index}`}
                          >
                            <TableCell>{item.source_type}</TableCell>
                            <TableCell>{item.status}</TableCell>
                            <TableCell className="text-xs">{item.gap_type}</TableCell>
                            <TableCell className="text-xs">
                              {item.affected_rules.length === 0
                                ? '—'
                                : item.affected_rules.join(', ')}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            </div>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>False-positive review queue</CardTitle>
              <CardDescription>
                Proposed rule changes are recommendations only. Apply any change through the
                existing immutable version workflow.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {formError ? <p className="pb-3 text-sm text-red-300">{formError}</p> : null}
              {reviewsQuery.isPending ? (
                <Skeleton className="h-32 w-full" />
              ) : reviews.length === 0 ? (
                <UnavailableState
                  title="No feedback reviews"
                  reason="No analyst feedback has been submitted for review yet."
                />
              ) : (
                <div className="space-y-3">
                  {reviews.map((item) => (
                    <form
                      key={item.id}
                      className="grid gap-3 rounded-lg border border-ink-700 bg-ink-950/60 p-4 lg:grid-cols-[1fr_180px_1fr_auto]"
                      onSubmit={(event) => submitReview(event, item.feedback_id)}
                    >
                      <div>
                        <p className="text-sm text-slate-200">
                          {item.rule_key} · {item.feedback_label}
                        </p>
                        <p className="text-xs text-slate-500">
                          {item.rule_version ?? 'no version'} · {item.status}
                        </p>
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor={`decision-${item.id}`}>Decision</Label>
                        <select
                          id={`decision-${item.id}`}
                          className="h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-200"
                          value={decisions[item.feedback_id] ?? 'reviewed'}
                          onChange={(event) =>
                            setDecisions((current) => ({
                              ...current,
                              [item.feedback_id]: event.target.value as FeedbackReviewDecision,
                            }))
                          }
                          disabled={!canWriteRules}
                        >
                          <option value="reviewed">reviewed</option>
                          <option value="rule_change_proposed">rule_change_proposed</option>
                          <option value="closed_no_change">closed_no_change</option>
                        </select>
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor={`reason-${item.id}`}>Reason</Label>
                        <Input
                          id={`reason-${item.id}`}
                          value={reasons[item.feedback_id] ?? ''}
                          onChange={(event) =>
                            setReasons((current) => ({
                              ...current,
                              [item.feedback_id]: event.target.value,
                            }))
                          }
                          placeholder="Optional review reason"
                          disabled={!canWriteRules}
                        />
                      </div>
                      <div className="flex items-end">
                        <Button
                          type="submit"
                          size="sm"
                          disabled={!canWriteRules || review.isPending}
                        >
                          Record review
                        </Button>
                      </div>
                      {item.reason ? (
                        <p className="text-xs text-slate-500 lg:col-span-4">
                          Prior reason: {item.reason}
                        </p>
                      ) : null}
                      {item.version_id ? (
                        <p className="font-mono text-xs text-slate-600 lg:col-span-4">
                          Version snapshot {item.version_id}
                        </p>
                      ) : null}
                    </form>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Limitations</CardTitle>
              <CardDescription>
                Safety and derivation constraints returned by the API.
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
