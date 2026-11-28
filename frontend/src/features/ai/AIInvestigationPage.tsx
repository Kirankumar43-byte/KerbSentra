import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw, Sparkles } from 'lucide-react';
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
import type {
  AISubjectType,
  InvestigationCreatePayload,
  InvestigationRunView,
  ModelConfigurationUpdatePayload,
} from '@/types/api';

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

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

function statusVariant(status: string): 'success' | 'warning' | 'danger' {
  if (status === 'completed') {
    return 'success';
  }
  return status === 'invalid_output' ? 'warning' : 'danger';
}

function unique(values: string[]): string[] {
  return Array.from(new Set(values));
}

export function AIInvestigationPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const permissions = user?.permissions ?? [];
  const canRead = permissions.includes('ai.read');
  const canInvoke = permissions.includes('ai.invoke');
  const canConfigure = permissions.includes('ai.configure');
  const { enabled: demoEnabled } = useDemoMode();

  const [subjectType, setSubjectType] = useState<AISubjectType>('identity');
  const [subjectId, setSubjectId] = useState('');
  const [focus, setFocus] = useState('');
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [modelName, setModelName] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [secretRef, setSecretRef] = useState('');

  const runsQuery = useQuery({
    queryKey: ['phase8', 'ai', 'runs'],
    queryFn: () => api.investigations(tokens, { limit: 50 }),
    enabled: canRead,
  });
  const configurationsQuery = useQuery({
    queryKey: ['phase8', 'ai', 'configurations'],
    queryFn: () => api.modelConfigurations(tokens),
    enabled: canRead,
  });
  const detailQuery = useQuery({
    queryKey: ['phase8', 'ai', 'run', selectedRunId],
    queryFn: () => api.investigationDetail(tokens, selectedRunId ?? ''),
    enabled: canRead && Boolean(selectedRunId),
  });
  const qualityQuery = useQuery({
    queryKey: ['phase10', 'quality-check', selectedRunId],
    queryFn: () => api.qualityChecks(tokens, selectedRunId ?? ''),
    enabled: canRead && Boolean(selectedRunId),
  });

  const invalidateRuns = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase8', 'ai', 'runs'] });
  };
  const invalidateConfigurations = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase8', 'ai', 'configurations'] });
  };

  const create = useMutation({
    mutationFn: (payload: InvestigationCreatePayload) => api.createInvestigation(tokens, payload),
    onSuccess: (run) => {
      setFormError(null);
      setSelectedRunId(run.id);
      invalidateRuns();
    },
  });

  const updateConfiguration = useMutation({
    mutationFn: (payload: ModelConfigurationUpdatePayload) => {
      const configuration = configurationsQuery.data?.items[0];
      if (!configuration) {
        throw new Error('No model configuration is available.');
      }
      return api.updateModelConfiguration(tokens, configuration.id, payload);
    },
    onSuccess: invalidateConfigurations,
  });

  const checkQuality = useMutation({
    mutationFn: () => api.runQualityCheck(tokens, selectedRunId ?? ''),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['phase10', 'quality-check', selectedRunId],
      });
    },
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!uuidPattern.test(subjectId.trim())) {
      setFormError('Enter a valid identity or asset UUID.');
      return;
    }
    create.mutate({
      subject_type: subjectType,
      subject_id: subjectId.trim(),
      focus: focus.trim() || null,
    });
  };

  const saveConfiguration = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const payload: ModelConfigurationUpdatePayload = {};
    if (modelName.trim()) {
      payload.model_name = modelName.trim();
    }
    if (baseUrl.trim()) {
      payload.base_url = baseUrl.trim();
    }
    if (secretRef.trim()) {
      payload.secret_ref = secretRef.trim();
    }
    if (Object.keys(payload).length === 0) {
      setFormError('Enter at least one configuration value to save.');
      return;
    }
    setFormError(null);
    updateConfiguration.mutate(payload);
  };

  const runs = runsQuery.data?.items ?? [];
  const selectedRun = detailQuery.data;
  const selectedQuality = qualityQuery.data?.items[0];
  const configuration = configurationsQuery.data?.items[0];
  const queryError =
    runsQuery.error ??
    configurationsQuery.error ??
    detailQuery.error ??
    qualityQuery.error ??
    checkQuality.error;
  const limitations = unique([
    ...(runsQuery.data?.limitations ?? []),
    ...(configurationsQuery.data?.limitations ?? []),
    ...(selectedRun?.limitations ?? []),
    ...(selectedQuality?.limitations ?? []),
    ...(qualityQuery.data?.limitations ?? []),
  ]);

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="AI Investigations"
        description="Optional model-generated explanations over stored investigation context. AI output is never evidence and never performs a response action."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              void runsQuery.refetch();
              void configurationsQuery.refetch();
              if (selectedRunId) {
                void detailQuery.refetch();
                void qualityQuery.refetch();
              }
            }}
            disabled={runsQuery.isFetching || configurationsQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {!canRead ? (
        <UnavailableState
          title="AI read permission required"
          reason="Your operator role does not include ai.read, so no AI runs or model configuration are displayed."
        />
      ) : (
        <>
          {queryError ? (
            <ErrorState
              message={errorMessage(queryError)}
              onRetry={() => {
                void runsQuery.refetch();
                void configurationsQuery.refetch();
              }}
            />
          ) : null}
          {formError ? <ErrorState message={formError} /> : null}
          {create.error ? <ErrorState message={errorMessage(create.error)} /> : null}
          {updateConfiguration.error ? (
            <ErrorState message={errorMessage(updateConfiguration.error)} />
          ) : null}

          <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-100">
            <div className="flex items-center gap-2 font-medium">
              <Sparkles className="h-4 w-4" />
              Model-generated analysis
            </div>
            <p className="mt-1 text-amber-100/80">
              These explanations are untrusted assistance only. They do not create detections,
              incidents, or response actions, and evidence references are validated against the
              stored investigation context.
            </p>
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Run an investigation</CardTitle>
                <CardDescription>
                  POST /api/v1/investigations with a subject-scoped identifier and optional focus.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {!canInvoke ? (
                  <UnavailableState
                    title="Invoke permission required"
                    reason="Your operator role does not include ai.invoke."
                  />
                ) : (
                  <form className="space-y-4" onSubmit={submit}>
                    <div className="space-y-2">
                      <Label htmlFor="subject-type">Subject type</Label>
                      <select
                        id="subject-type"
                        className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-200"
                        value={subjectType}
                        onChange={(event) => setSubjectType(event.target.value as AISubjectType)}
                      >
                        <option value="identity">Identity</option>
                        <option value="asset">Asset</option>
                      </select>
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="subject-id">Subject UUID</Label>
                      <Input
                        id="subject-id"
                        value={subjectId}
                        onChange={(event) => setSubjectId(event.target.value)}
                        placeholder="00000000-0000-4000-8000-000000000000"
                        autoComplete="off"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="focus">Focus (optional)</Label>
                      <textarea
                        id="focus"
                        className="min-h-20 w-full rounded-md border border-ink-700 bg-ink-950 px-3 py-2 text-sm text-slate-200"
                        value={focus}
                        maxLength={500}
                        onChange={(event) => setFocus(event.target.value)}
                        placeholder="Summarize authentication failures"
                      />
                    </div>
                    <Button type="submit" size="sm" disabled={create.isPending}>
                      {create.isPending ? 'Running…' : 'Run AI investigation'}
                    </Button>
                  </form>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Model configuration</CardTitle>
                <CardDescription>
                  Private Ollama base URL, model identifier, and enable state.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {configurationsQuery.isPending ? (
                  <Skeleton className="h-28 w-full" />
                ) : !configuration ? (
                  <UnavailableState
                    title="No configuration returned"
                    reason="The model configuration API did not return a configuration row."
                  />
                ) : (
                  <div className="space-y-4">
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <p className="text-xs text-slate-500">Status</p>
                        <Badge variant={configuration.enabled ? 'success' : 'warning'}>
                          {configuration.enabled ? 'Enabled' : 'Disabled'}
                        </Badge>
                      </div>
                      <div>
                        <p className="text-xs text-slate-500">Model</p>
                        <p className="text-sm text-slate-200">{configuration.model_name}</p>
                      </div>
                      <div className="sm:col-span-2">
                        <p className="text-xs text-slate-500">Base URL</p>
                        <p className="break-all font-mono text-xs text-slate-300">
                          {configuration.base_url}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-slate-500">Secret reference</p>
                        <p className="text-sm text-slate-200">
                          {configuration.secret_configured ? 'Configured' : 'Not configured'}
                        </p>
                      </div>
                    </div>

                    {canConfigure ? (
                      <form
                        className="space-y-3 border-t border-ink-800 pt-4"
                        onSubmit={saveConfiguration}
                      >
                        <div className="grid gap-3 sm:grid-cols-2">
                          <div className="space-y-2">
                            <Label htmlFor="model-name">Model name</Label>
                            <Input
                              id="model-name"
                              value={modelName}
                              onChange={(event) => setModelName(event.target.value)}
                              placeholder={configuration.model_name}
                            />
                          </div>
                          <div className="space-y-2">
                            <Label htmlFor="base-url">Private base URL</Label>
                            <Input
                              id="base-url"
                              value={baseUrl}
                              onChange={(event) => setBaseUrl(event.target.value)}
                              placeholder={configuration.base_url}
                            />
                          </div>
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="secret-ref">Secret reference</Label>
                          <Input
                            id="secret-ref"
                            value={secretRef}
                            onChange={(event) => setSecretRef(event.target.value)}
                            placeholder="Optional environment secret reference"
                          />
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Button type="submit" size="sm" disabled={updateConfiguration.isPending}>
                            Save configuration
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            disabled={updateConfiguration.isPending}
                            onClick={() =>
                              updateConfiguration.mutate({ enabled: !configuration.enabled })
                            }
                          >
                            {configuration.enabled ? 'Disable AI' : 'Enable AI'}
                          </Button>
                        </div>
                      </form>
                    ) : (
                      <p className="text-xs text-slate-500">
                        ai.configure is required to change model settings.
                      </p>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Recent runs</CardTitle>
              <CardDescription>
                Stored run outcomes with request hashes and validation status.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {runsQuery.isPending ? (
                <Skeleton className="h-24 w-full" />
              ) : runs.length === 0 ? (
                <UnavailableState
                  title="No AI runs returned"
                  reason="No investigation runs have been stored for this console."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Created</TableHead>
                      <TableHead>Subject</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Model</TableHead>
                      <TableHead>Request hash</TableHead>
                      <TableHead>Detail</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {runs.map((run) => (
                      <TableRow key={run.id}>
                        <TableCell className="whitespace-nowrap text-xs">
                          {formatTimestamp(run.created_at)}
                        </TableCell>
                        <TableCell className="text-xs">
                          {run.subject_type}: {run.subject_id}
                        </TableCell>
                        <TableCell>
                          <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
                        </TableCell>
                        <TableCell className="text-xs">{run.model_name}</TableCell>
                        <TableCell className="font-mono text-xs text-slate-400">
                          {run.request_sha256.slice(0, 12)}
                        </TableCell>
                        <TableCell>
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedRunId(run.id)}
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
              <CardTitle>Selected explanation</CardTitle>
              <CardDescription>
                Model-generated output. Evidence references and MITRE identifiers were validated
                server-side.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!selectedRun ? (
                <UnavailableState
                  title="No run selected"
                  reason="Choose a run from the table or complete the investigation form."
                />
              ) : detailQuery.isFetching ? (
                <Skeleton className="h-40 w-full" />
              ) : (
                <RunOutput run={selectedRun} />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Quality check</CardTitle>
                <CardDescription>
                  Deterministic checks over stored runs and regenerated context. Recommendations are
                  not evidence and never create alerts, incidents, rules, or response actions.
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!selectedRunId || !canInvoke || checkQuality.isPending}
                onClick={() => checkQuality.mutate()}
              >
                Run quality check
              </Button>
            </CardHeader>
            <CardContent>
              {!selectedRunId ? (
                <UnavailableState
                  title="No run selected"
                  reason="Choose a stored run before requesting a quality check."
                />
              ) : !canInvoke ? (
                <UnavailableState
                  title="Quality checks unavailable"
                  reason="Running a quality check requires ai.invoke permission."
                />
              ) : qualityQuery.isPending ? (
                <Skeleton className="h-32 w-full" />
              ) : !selectedQuality ? (
                <UnavailableState
                  title="No quality check stored"
                  reason="Run a deterministic quality check for this stored investigation."
                />
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        selectedQuality.status === 'passed'
                          ? 'success'
                          : selectedQuality.status === 'needs_review'
                            ? 'warning'
                            : 'danger'
                      }
                    >
                      {selectedQuality.status}
                    </Badge>
                    <span className="text-xs text-slate-500">
                      {selectedQuality.method_version} ·{' '}
                      {formatTimestamp(selectedQuality.created_at)}
                    </span>
                  </div>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Code</TableHead>
                        <TableHead>Passed</TableHead>
                        <TableHead>Detail</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {selectedQuality.checks.map((item) => (
                        <TableRow key={item.code}>
                          <TableCell className="font-mono text-xs">{item.code}</TableCell>
                          <TableCell>{item.passed ? 'yes' : 'no'}</TableCell>
                          <TableCell className="text-xs text-slate-400">{item.detail}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                  <div>
                    <p className="text-xs text-slate-500">Recommendations</p>
                    {selectedQuality.recommendations.length === 0 ? (
                      <p className="pt-1 text-sm text-slate-500">No recommendations returned.</p>
                    ) : (
                      <ul className="list-disc space-y-2 pl-5 pt-1 text-sm text-slate-400">
                        {selectedQuality.recommendations.map((recommendation) => (
                          <li key={recommendation}>{recommendation}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Limitations</CardTitle>
              <CardDescription>Safety constraints returned by the AI API.</CardDescription>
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

function RunOutput({ run }: { run: InvestigationRunView }) {
  const response = run.response;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
        <Badge variant="warning">Model-generated</Badge>
        <span className="text-xs text-slate-500">
          {run.model_name} · {formatTimestamp(run.finished_at)}
        </span>
      </div>

      {run.error ? (
        <div className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {run.error}
        </div>
      ) : null}

      {!response ? (
        <UnavailableState
          title="No model output stored"
          reason="The run completed without a valid response object."
        />
      ) : (
        <>
          <div>
            <p className="text-xs text-slate-500">Summary</p>
            <p className="text-sm text-slate-200">{response.summary}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Severity rationale</p>
            <p className="text-sm text-slate-200">{response.severity_rationale}</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-slate-500">Confidence</p>
              <p className="text-sm text-slate-200">{response.confidence.toFixed(2)}</p>
              <p className="mt-1 text-xs text-slate-400">{response.confidence_basis}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Evidence references</p>
              <ul className="mt-1 space-y-1">
                {response.evidence.map((evidence) => (
                  <li key={`${evidence.type}-${evidence.id}`} className="text-xs">
                    <Badge variant="neutral" className="mr-2">
                      {evidence.type}
                    </Badge>
                    <span className="font-mono text-slate-300">{evidence.id}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <div>
              <p className="text-xs text-slate-500">MITRE mapping</p>
              {response.mitre_mapping.length === 0 ? (
                <p className="text-sm text-slate-500">No mapping returned.</p>
              ) : (
                <ul className="mt-1 space-y-2">
                  {response.mitre_mapping.map((mapping) => (
                    <li key={mapping.technique_id} className="text-sm text-slate-200">
                      <span className="font-mono">{mapping.technique_id}</span> —{' '}
                      {mapping.rationale}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <p className="text-xs text-slate-500">Recommended actions</p>
              {response.recommended_actions.length === 0 ? (
                <p className="text-sm text-slate-500">No actions returned.</p>
              ) : (
                <ul className="mt-1 space-y-2">
                  {response.recommended_actions.map((action, index) => (
                    <li key={`${action.type}-${index}`} className="text-sm text-slate-200">
                      <Badge variant="neutral" className="mr-2">
                        {action.type}
                      </Badge>
                      {action.rationale}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
          <div>
            <p className="text-xs text-slate-500">Investigation steps</p>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-300">
              {response.investigation_steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ul>
          </div>
          {response.missing_evidence.length > 0 ? (
            <div>
              <p className="text-xs text-slate-500">Missing evidence</p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-400">
                {response.missing_evidence.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <div>
            <p className="text-xs text-slate-500">Output limitations</p>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-400">
              {response.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
