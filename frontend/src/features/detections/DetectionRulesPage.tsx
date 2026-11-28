import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, RefreshCw } from 'lucide-react';
import { useState } from 'react';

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
import type { DetectionRuleView, ReplayResponse, RuleTestRunResponse, Severity } from '@/types/api';

const defaultDefinition = `{
  "schema_version": 1,
  "required_sources": ["security"],
  "required_fields": ["action", "identity_name"],
  "selection": {
    "all": [
      {"field": "action", "op": "eq", "value": "logon_failed"},
      {"field": "identity_name", "op": "present"}
    ]
  },
  "correlation": {"fields": ["identity_name"]},
  "window_seconds": 300,
  "threshold": {"count": 3, "distinct_field": null, "distinct_min": null},
  "dedupe_bucket_seconds": 300,
  "suppression_seconds": 900,
  "evidence_fields": ["id", "occurred_at", "provider", "event_code", "action", "outcome", "identity_name", "target_identity_name", "asset_name", "source_ip", "attributes"]
}`;

interface RuleFormState {
  key: string;
  title: string;
  description: string;
  severity: Severity;
  rationale: string;
  falsePositiveNotes: string;
  techniqueId: string;
  techniqueName: string;
  definition: string;
  enabled: boolean;
}

interface VersionFormState {
  version: string;
  severity: Severity;
  rationale: string;
  falsePositiveNotes: string;
  techniqueId: string;
  techniqueName: string;
  definition: string;
}

interface SigmaFormState {
  key: string;
  sigmaSource: string;
  enabled: boolean;
}

const emptyRuleForm: RuleFormState = {
  key: '',
  title: '',
  description: '',
  severity: 'medium',
  rationale: '',
  falsePositiveNotes: '',
  techniqueId: 'T1110',
  techniqueName: 'Brute Force',
  definition: defaultDefinition,
  enabled: false,
};

const emptyVersionForm: VersionFormState = {
  version: '1.1.0',
  severity: 'high',
  rationale: '',
  falsePositiveNotes: '',
  techniqueId: 'T1110',
  techniqueName: 'Brute Force',
  definition: defaultDefinition,
};

const emptySigmaForm: SigmaFormState = { key: '', sigmaSource: '', enabled: false };

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function statusVariant(status: string): 'success' | 'warning' | 'neutral' {
  if (status === 'active') {
    return 'success';
  }
  return status === 'draft' ? 'warning' : 'neutral';
}

function parseDefinition(value: string): Record<string, unknown> {
  const parsed: unknown = JSON.parse(value);
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    throw new Error('Definition must be a JSON object.');
  }
  return parsed as Record<string, unknown>;
}

export function DetectionRulesPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canWrite = user?.permissions.includes('rules.write') ?? false;
  const canReplay = user?.permissions.includes('rules.replay') ?? false;
  const [showCreate, setShowCreate] = useState(false);
  const [showSigma, setShowSigma] = useState(false);
  const [showVersion, setShowVersion] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [ruleForm, setRuleForm] = useState<RuleFormState>(emptyRuleForm);
  const [versionForm, setVersionForm] = useState<VersionFormState>(emptyVersionForm);
  const [sigmaForm, setSigmaForm] = useState<SigmaFormState>(emptySigmaForm);
  const [formError, setFormError] = useState<string | null>(null);
  const [tests, setTests] = useState<RuleTestRunResponse | null>(null);
  const [replayResult, setReplayResult] = useState<ReplayResponse | null>(null);
  const { enabled: demoEnabled } = useDemoMode();

  const rulesQuery = useQuery({
    queryKey: ['detections', 'rules'],
    queryFn: () => api.rules(tokens),
  });

  const invalidateRules = () => {
    void queryClient.invalidateQueries({ queryKey: ['detections', 'rules'] });
  };

  const createMutation = useMutation({
    mutationFn: async () => {
      const definition = parseDefinition(ruleForm.definition);
      const techniques = [{ id: ruleForm.techniqueId, name: ruleForm.techniqueName }];
      const validation = await api.validateRule(tokens, {
        source_type: 'native',
        definition,
        mitre_techniques: techniques,
      });
      if (!validation.valid) {
        throw new Error(validation.errors.join('; '));
      }
      return api.createRule(tokens, {
        key: ruleForm.key,
        title: ruleForm.title,
        description: ruleForm.description,
        severity: ruleForm.severity,
        rationale: ruleForm.rationale,
        false_positive_notes: ruleForm.falsePositiveNotes,
        source_type: 'native',
        definition,
        mitre_techniques: techniques,
        enabled: ruleForm.enabled,
      });
    },
    onSuccess: () => {
      setFormError(null);
      setShowCreate(false);
      setRuleForm(emptyRuleForm);
      invalidateRules();
    },
  });

  const sigmaMutation = useMutation({
    mutationFn: () =>
      api.importSigmaRule(tokens, {
        key: sigmaForm.key,
        sigma_source: sigmaForm.sigmaSource,
        enabled: sigmaForm.enabled,
      }),
    onSuccess: () => {
      setFormError(null);
      setShowSigma(false);
      setSigmaForm(emptySigmaForm);
      invalidateRules();
    },
  });

  const versionMutation = useMutation({
    mutationFn: (ruleId: string) =>
      api.createRuleVersion(tokens, ruleId, {
        version: versionForm.version,
        severity: versionForm.severity,
        rationale: versionForm.rationale,
        false_positive_notes: versionForm.falsePositiveNotes,
        source_type: 'native',
        definition: parseDefinition(versionForm.definition),
        mitre_techniques: [{ id: versionForm.techniqueId, name: versionForm.techniqueName }],
        enabled: true,
      }),
    onSuccess: () => {
      setFormError(null);
      setShowVersion(false);
      setVersionForm(emptyVersionForm);
      invalidateRules();
    },
  });

  const statusMutation = useMutation({
    mutationFn: (ruleId: string) => api.updateRule(tokens, ruleId, { status: 'disabled' }),
    onSuccess: invalidateRules,
  });

  const testsMutation = useMutation({
    mutationFn: (ruleId: string) => api.runRuleTests(tokens, ruleId),
    onSuccess: (result) => {
      setReplayResult(null);
      setTests(result);
    },
  });

  const replayMutation = useMutation({
    mutationFn: (ruleId: string) => {
      const now = Date.now();
      return api.replayRule(tokens, ruleId, {
        start: new Date(now - 60 * 60 * 1000).toISOString(),
        end: new Date(now + 5 * 60 * 1000).toISOString(),
      });
    },
    onSuccess: (result) => {
      setTests(null);
      setReplayResult(result);
      invalidateRules();
    },
  });

  const rules = rulesQuery.data?.items ?? [];
  const selectedRule: DetectionRuleView | undefined = rules.find((rule) => rule.id === selectedId);
  const latestVersion = selectedRule?.latest_version;

  const runAction = (action: () => void) => {
    setFormError(null);
    action();
  };

  const mutationError = [createMutation, sigmaMutation, versionMutation, statusMutation].find(
    (mutation) => mutation.isError,
  )?.error;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Detection rules"
        description="Rule catalog, fixture results, and bounded replay over stored normalized events. All findings are deterministic signals, not confirmed incidents."
        actions={
          <Badge variant="neutral" className="gap-1.5">
            <Play className="h-3.5 w-3.5" />
            API-backed
          </Badge>
        }
      />

      {canWrite ? (
        <Card>
          <CardHeader className="flex-row flex-wrap items-center justify-between space-y-0">
            <div>
              <CardTitle>Rule authoring</CardTitle>
              <CardDescription>
                Create native rules, import the documented Sigma subset, or publish a new version.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant={showCreate ? 'secondary' : 'default'}
                onClick={() => runAction(() => setShowCreate(!showCreate))}
              >
                {showCreate ? 'Close native form' : 'New native rule'}
              </Button>
              <Button
                type="button"
                size="sm"
                variant={showSigma ? 'secondary' : 'outline'}
                onClick={() => runAction(() => setShowSigma(!showSigma))}
              >
                {showSigma ? 'Close Sigma form' : 'Import Sigma'}
              </Button>
              <Button
                type="button"
                size="sm"
                variant={showVersion ? 'secondary' : 'outline'}
                disabled={!selectedRule}
                onClick={() => runAction(() => setShowVersion(!showVersion))}
              >
                {showVersion ? 'Close version form' : 'Publish version'}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            {formError ? <ErrorState message={formError} /> : null}
            {mutationError ? <ErrorState message={errorMessage(mutationError)} /> : null}

            {showCreate ? (
              <form
                className="grid gap-4 lg:grid-cols-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  runAction(() => createMutation.mutate());
                }}
              >
                <div className="space-y-1">
                  <Label htmlFor="rule-key">Rule key</Label>
                  <Input
                    id="rule-key"
                    value={ruleForm.key}
                    onChange={(event) => setRuleForm({ ...ruleForm, key: event.target.value })}
                    placeholder="KS-CUSTOM-001"
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="rule-title">Title</Label>
                  <Input
                    id="rule-title"
                    value={ruleForm.title}
                    onChange={(event) => setRuleForm({ ...ruleForm, title: event.target.value })}
                    required
                  />
                </div>
                <div className="lg:col-span-2 space-y-1">
                  <Label htmlFor="rule-description">Description</Label>
                  <Input
                    id="rule-description"
                    value={ruleForm.description}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, description: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="rule-severity">Severity</Label>
                  <select
                    id="rule-severity"
                    className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                    value={ruleForm.severity}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, severity: event.target.value as Severity })
                    }
                  >
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="critical">critical</option>
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label htmlFor="rule-technique">ATT&amp;CK ID</Label>
                    <Input
                      id="rule-technique"
                      value={ruleForm.techniqueId}
                      onChange={(event) =>
                        setRuleForm({ ...ruleForm, techniqueId: event.target.value })
                      }
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="rule-technique-name">ATT&amp;CK name</Label>
                    <Input
                      id="rule-technique-name"
                      value={ruleForm.techniqueName}
                      onChange={(event) =>
                        setRuleForm({ ...ruleForm, techniqueName: event.target.value })
                      }
                      required
                    />
                  </div>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="rule-rationale">Rationale</Label>
                  <Input
                    id="rule-rationale"
                    value={ruleForm.rationale}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, rationale: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="rule-false-positives">False-positive notes</Label>
                  <Input
                    id="rule-false-positives"
                    value={ruleForm.falsePositiveNotes}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, falsePositiveNotes: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="lg:col-span-2 space-y-1">
                  <Label htmlFor="rule-definition">Native definition JSON</Label>
                  <textarea
                    id="rule-definition"
                    className="min-h-56 w-full rounded-md border border-ink-700 bg-ink-950 p-3 font-mono text-xs text-slate-100"
                    value={ruleForm.definition}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, definition: event.target.value })
                    }
                    spellCheck={false}
                  />
                </div>
                <label className="flex items-center gap-2 text-sm text-slate-300">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-accent-400"
                    checked={ruleForm.enabled}
                    onChange={(event) =>
                      setRuleForm({ ...ruleForm, enabled: event.target.checked })
                    }
                  />
                  Publish an enabled version immediately
                </label>
                <div className="flex items-end justify-end">
                  <Button type="submit" size="sm" disabled={createMutation.isPending}>
                    Validate and create
                  </Button>
                </div>
              </form>
            ) : null}

            {showSigma ? (
              <form
                className="grid gap-4 lg:grid-cols-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  runAction(() => sigmaMutation.mutate());
                }}
              >
                <div className="space-y-1">
                  <Label htmlFor="sigma-key">Rule key</Label>
                  <Input
                    id="sigma-key"
                    value={sigmaForm.key}
                    onChange={(event) => setSigmaForm({ ...sigmaForm, key: event.target.value })}
                    placeholder="KS-SIGMA-001"
                    required
                  />
                </div>
                <label className="flex items-center gap-2 self-end text-sm text-slate-300">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-accent-400"
                    checked={sigmaForm.enabled}
                    onChange={(event) =>
                      setSigmaForm({ ...sigmaForm, enabled: event.target.checked })
                    }
                  />
                  Enable imported version
                </label>
                <div className="lg:col-span-2 space-y-1">
                  <Label htmlFor="sigma-source">Sigma YAML</Label>
                  <textarea
                    id="sigma-source"
                    className="min-h-56 w-full rounded-md border border-ink-700 bg-ink-950 p-3 font-mono text-xs text-slate-100"
                    value={sigmaForm.sigmaSource}
                    onChange={(event) =>
                      setSigmaForm({ ...sigmaForm, sigmaSource: event.target.value })
                    }
                    spellCheck={false}
                    required
                  />
                </div>
                <div className="lg:col-span-2 flex justify-end">
                  <Button type="submit" size="sm" disabled={sigmaMutation.isPending}>
                    Import Sigma subset
                  </Button>
                </div>
              </form>
            ) : null}

            {showVersion && selectedRule ? (
              <form
                className="grid gap-4 lg:grid-cols-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  runAction(() => versionMutation.mutate(selectedRule.id));
                }}
              >
                <div className="space-y-1">
                  <Label htmlFor="version-number">Version</Label>
                  <Input
                    id="version-number"
                    value={versionForm.version}
                    onChange={(event) =>
                      setVersionForm({ ...versionForm, version: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="version-severity">Severity</Label>
                  <select
                    id="version-severity"
                    className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                    value={versionForm.severity}
                    onChange={(event) =>
                      setVersionForm({ ...versionForm, severity: event.target.value as Severity })
                    }
                  >
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="critical">critical</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="version-rationale">Rationale</Label>
                  <Input
                    id="version-rationale"
                    value={versionForm.rationale}
                    onChange={(event) =>
                      setVersionForm({ ...versionForm, rationale: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="version-false-positives">False-positive notes</Label>
                  <Input
                    id="version-false-positives"
                    value={versionForm.falsePositiveNotes}
                    onChange={(event) =>
                      setVersionForm({ ...versionForm, falsePositiveNotes: event.target.value })
                    }
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label htmlFor="version-technique">ATT&amp;CK ID</Label>
                    <Input
                      id="version-technique"
                      value={versionForm.techniqueId}
                      onChange={(event) =>
                        setVersionForm({ ...versionForm, techniqueId: event.target.value })
                      }
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="version-technique-name">ATT&amp;CK name</Label>
                    <Input
                      id="version-technique-name"
                      value={versionForm.techniqueName}
                      onChange={(event) =>
                        setVersionForm({ ...versionForm, techniqueName: event.target.value })
                      }
                      required
                    />
                  </div>
                </div>
                <div className="lg:col-span-2 space-y-1">
                  <Label htmlFor="version-definition">Native definition JSON</Label>
                  <textarea
                    id="version-definition"
                    className="min-h-48 w-full rounded-md border border-ink-700 bg-ink-950 p-3 font-mono text-xs text-slate-100"
                    value={versionForm.definition}
                    onChange={(event) =>
                      setVersionForm({ ...versionForm, definition: event.target.value })
                    }
                    spellCheck={false}
                  />
                </div>
                <div className="lg:col-span-2 flex justify-end">
                  <Button type="submit" size="sm" disabled={versionMutation.isPending}>
                    Publish enabled version
                  </Button>
                </div>
              </form>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {rulesQuery.error ? (
        <ErrorState
          message={errorMessage(rulesQuery.error)}
          onRetry={() => void rulesQuery.refetch()}
        />
      ) : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Catalog</CardTitle>
            <CardDescription>
              Select a rule to inspect versions, fixture results, and bounded replay output.
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void rulesQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </CardHeader>
        <CardContent>
          {rulesQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : rules.length === 0 ? (
            <UnavailableState
              title="No rules available"
              reason="The rule catalog is loaded from the authenticated detection API."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rule</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Latest version</TableHead>
                  <TableHead>Tests</TableHead>
                  <TableHead>Techniques</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rules.map((rule) => (
                  <TableRow key={rule.id}>
                    <TableCell>
                      <div className="font-medium">{rule.title}</div>
                      <div className="text-xs text-slate-500">{rule.key}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(rule.status)}>{rule.status}</Badge>
                    </TableCell>
                    <TableCell>
                      {rule.latest_version ? (
                        <>
                          <div className="font-medium">{rule.latest_version.version}</div>
                          <div className="text-xs text-slate-500">
                            {rule.latest_version.severity} · {rule.latest_version.source_type}
                          </div>
                        </>
                      ) : (
                        '—'
                      )}
                    </TableCell>
                    <TableCell>
                      {rule.versions.reduce((count, version) => count + version.tests.length, 0)}
                    </TableCell>
                    <TableCell>
                      {rule.latest_version?.mitre_techniques.map((item) => item.id).join(', ') ||
                        '—'}
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant={selectedId === rule.id ? 'secondary' : 'outline'}
                          onClick={() => {
                            setSelectedId(rule.id);
                            setTests(null);
                            setReplayResult(null);
                          }}
                        >
                          Inspect
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={testsMutation.isPending}
                          onClick={() => testsMutation.mutate(rule.id)}
                        >
                          Run tests
                        </Button>
                        {canReplay ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={replayMutation.isPending}
                            onClick={() => replayMutation.mutate(rule.id)}
                          >
                            Replay
                          </Button>
                        ) : null}
                        {canWrite && rule.status === 'active' ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            disabled={statusMutation.isPending}
                            onClick={() => statusMutation.mutate(rule.id)}
                          >
                            Disable
                          </Button>
                        ) : null}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {selectedRule ? (
        <Card>
          <CardHeader>
            <CardTitle>{selectedRule.title}</CardTitle>
            <CardDescription>
              Last updated {formatTimestamp(selectedRule.updated_at)}. Evidence remains linked to
              stored normalized events only.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {latestVersion ? (
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <p className="text-xs text-slate-500">Version</p>
                  <p className="text-sm text-slate-200">{latestVersion.version}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Published</p>
                  <p className="text-sm text-slate-200">
                    {latestVersion.published_at
                      ? formatTimestamp(latestVersion.published_at)
                      : 'not published'}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Source</p>
                  <p className="text-sm text-slate-200">
                    {latestVersion.source_type}
                    {latestVersion.sigma_sha256 ? ' · hash recorded' : ''}
                  </p>
                </div>
              </div>
            ) : null}

            {tests ? (
              <div>
                <p className="pb-2 text-sm font-medium text-slate-200">Fixture results</p>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Test</TableHead>
                      <TableHead>Kind</TableHead>
                      <TableHead>Result</TableHead>
                      <TableHead>Alerts</TableHead>
                      <TableHead>Passed</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {tests.results.map((result) => (
                      <TableRow key={result.test_id}>
                        <TableCell>{result.name}</TableCell>
                        <TableCell>{result.kind}</TableCell>
                        <TableCell>{result.result}</TableCell>
                        <TableCell>{result.alert_count}</TableCell>
                        <TableCell>
                          <Badge variant={result.passed ? 'success' : 'danger'}>
                            {result.passed ? 'passed' : 'failed'}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            ) : null}

            {replayResult ? (
              <div className="grid gap-3 sm:grid-cols-4">
                <div>
                  <p className="text-xs text-slate-500">Events evaluated</p>
                  <p className="text-sm text-slate-200">{replayResult.events_evaluated}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Rules evaluated</p>
                  <p className="text-sm text-slate-200">{replayResult.rules_evaluated}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Alerts created</p>
                  <p className="text-sm text-slate-200">{replayResult.alerts_created}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Alerts suppressed</p>
                  <p className="text-sm text-slate-200">{replayResult.alerts_suppressed}</p>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </>
  );
}
