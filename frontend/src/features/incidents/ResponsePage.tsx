import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';

import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { ErrorState, UnavailableState } from '@/components/common/States';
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
import { demoPlaybooks, demoResponseRequests } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/services/api';
import type { ResponseApprovalStatus } from '@/types/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function approvalVariant(
  status: ResponseApprovalStatus,
): 'neutral' | 'warning' | 'success' | 'danger' {
  if (status === 'approved') {
    return 'success';
  }
  if (status === 'pending') {
    return 'warning';
  }
  if (status === 'rejected' || status === 'expired') {
    return 'danger';
  }
  return 'neutral';
}

type ResponseTargetType = 'identity' | 'asset' | 'ip_address' | 'session';

export function ResponsePage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const queryClient = useQueryClient();
  const canRequest = user?.permissions.includes('response.request') ?? false;
  const canApprove = user?.permissions.includes('response.approve') ?? false;
  const canExecute = user?.permissions.includes('response.execute') ?? false;
  const [incidentId, setIncidentId] = useState('');
  const [playbookId, setPlaybookId] = useState('');
  const [targetType, setTargetType] = useState<ResponseTargetType>('identity');
  const [targetIdentifier, setTargetIdentifier] = useState('');
  const [environmentName, setEnvironmentName] = useState('local-simulation');
  const [reason, setReason] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const [executionResult, setExecutionResult] = useState<string | null>(null);

  const playbooksQuery = useQuery({
    queryKey: ['phase9', 'playbooks'],
    queryFn: () => api.playbooks(tokens),
    enabled: !demoEnabled,
  });
  const requestsQuery = useQuery({
    queryKey: ['phase9', 'response-requests', cursor],
    queryFn: () => api.responseRequests(tokens, { limit: 100, cursor }),
    enabled: !demoEnabled,
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase9', 'response-requests'] });
  };

  const requestMutation = useMutation({
    mutationFn: () =>
      api.createResponseRequest(tokens, {
        incident_id: incidentId.trim(),
        playbook_id: playbookId,
        target_type: targetType,
        target_identifier: targetIdentifier.trim(),
        environment_name: environmentName.trim(),
        reason: reason.trim(),
      }),
    onSuccess: () => {
      setTargetIdentifier('');
      setReason('');
      refresh();
    },
  });
  const decisionMutation = useMutation({
    mutationFn: (input: { approvalId: string; decision: 'approve' | 'reject' }) =>
      api.decideResponseRequest(tokens, input.approvalId, { decision: input.decision }),
    onSuccess: refresh,
  });
  const executeMutation = useMutation({
    mutationFn: (approvalId: string) => api.executeResponse(tokens, approvalId),
    onSuccess: (execution) => {
      setExecutionResult(`${execution.status}: ${JSON.stringify(execution.result)}`);
      refresh();
    },
  });

  const mutationError = [requestMutation, decisionMutation, executeMutation].find(
    (mutation) => mutation.isError,
  )?.error;
  const playbooks = demoEnabled ? demoPlaybooks : (playbooksQuery.data?.items ?? []);
  const requests = demoEnabled ? demoResponseRequests : (requestsQuery.data?.items ?? []);

  const submitRequest = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!incidentId.trim() || !playbookId || !targetIdentifier.trim() || !reason.trim()) {
      return;
    }
    requestMutation.mutate();
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Response Simulation"
        description="Request, approve, and execute simulated containment actions. No live remediation is performed."
        actions={
          <div className="flex gap-2">
            <Badge variant={demoEnabled ? 'warning' : 'neutral'}>
              {demoEnabled ? 'Demo data' : 'API-backed'}
            </Badge>
            <Badge variant="warning">Simulation only</Badge>
          </div>
        }
      />

      {mutationError ? <ErrorState message={errorMessage(mutationError)} /> : null}
      {executionResult ? (
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-slate-300">
              Diagnostic simulation result (not proof of remediation): {executionResult}
            </p>
          </CardContent>
        </Card>
      ) : null}

      {canRequest && !demoEnabled ? (
        <Card>
          <CardHeader>
            <CardTitle>Request simulation</CardTitle>
            <CardDescription>
              Enabled simulation playbooks are offered; live playbooks are rejected by the API.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={submitRequest}
              className="grid gap-3 md:grid-cols-2 xl:grid-cols-[1fr_1.5fr_1fr_1.5fr_1fr_2fr_auto] xl:items-end"
            >
              <div className="space-y-1">
                <Label htmlFor="response-request-incident">Incident ID</Label>
                <Input
                  id="response-request-incident"
                  value={incidentId}
                  onChange={(event) => setIncidentId(event.target.value)}
                  placeholder="UUID"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-request-playbook">Playbook</Label>
                <select
                  id="response-request-playbook"
                  className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                  value={playbookId}
                  onChange={(event) => setPlaybookId(event.target.value)}
                >
                  <option value="">Select playbook</option>
                  {playbooks
                    .filter((playbook) => playbook.enabled && playbook.mode === 'simulation')
                    .map((playbook) => (
                      <option key={playbook.id} value={playbook.id}>
                        {playbook.title}
                      </option>
                    ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-request-target-type">Target type</Label>
                <select
                  id="response-request-target-type"
                  className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                  value={targetType}
                  onChange={(event) => setTargetType(event.target.value as ResponseTargetType)}
                >
                  <option value="identity">identity</option>
                  <option value="asset">asset</option>
                  <option value="ip_address">ip_address</option>
                  <option value="session">session</option>
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-request-target">Target identifier</Label>
                <Input
                  id="response-request-target"
                  value={targetIdentifier}
                  onChange={(event) => setTargetIdentifier(event.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-request-environment">Environment</Label>
                <Input
                  id="response-request-environment"
                  value={environmentName}
                  onChange={(event) => setEnvironmentName(event.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-request-reason">Reason</Label>
                <Input
                  id="response-request-reason"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                />
              </div>
              <Button type="submit" disabled={requestMutation.isPending}>
                Request simulation
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[1fr_2fr]">
        <Card>
          <CardHeader>
            <CardTitle>Playbooks</CardTitle>
            <CardDescription>Static playbook catalog with live actions disabled.</CardDescription>
          </CardHeader>
          <CardContent>
            {playbooksQuery.error ? (
              <ErrorState message={errorMessage(playbooksQuery.error)} />
            ) : playbooksQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : playbooks.length === 0 ? (
              <UnavailableState title="No playbooks" />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Playbook</TableHead>
                    <TableHead>Mode</TableHead>
                    <TableHead>Enabled</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {playbooks.map((playbook) => (
                    <TableRow key={playbook.id}>
                      <TableCell>
                        <span className="block text-slate-100">{playbook.title}</span>
                        <span className="block text-xs text-slate-500">{playbook.key}</span>
                      </TableCell>
                      <TableCell>{playbook.mode}</TableCell>
                      <TableCell>{playbook.enabled ? 'yes' : 'no'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Approval queue</CardTitle>
            <CardDescription>
              Approval and execution remain separate, audited operations.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {requestsQuery.error ? (
              <ErrorState message={errorMessage(requestsQuery.error)} />
            ) : requests.length === 0 ? (
              <UnavailableState title="No response requests" />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Request</TableHead>
                    <TableHead>Incident</TableHead>
                    <TableHead>Target</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Expires</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {requests.map((request) => (
                    <TableRow key={request.id}>
                      <TableCell className="font-mono text-xs">{request.id}</TableCell>
                      <TableCell className="font-mono text-xs">{request.incident_id}</TableCell>
                      <TableCell>
                        {request.target_type}: {request.target_identifier}
                      </TableCell>
                      <TableCell>
                        <Badge variant={approvalVariant(request.status as ResponseApprovalStatus)}>
                          {request.status}
                        </Badge>
                      </TableCell>
                      <TableCell>{formatTimestamp(request.expires_at)}</TableCell>
                      <TableCell className="space-x-2 text-right">
                        {!demoEnabled && canApprove && request.status === 'pending' ? (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                decisionMutation.mutate({
                                  approvalId: request.id,
                                  decision: 'approve',
                                })
                              }
                            >
                              Approve
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                decisionMutation.mutate({
                                  approvalId: request.id,
                                  decision: 'reject',
                                })
                              }
                            >
                              Reject
                            </Button>
                          </>
                        ) : null}
                        {!demoEnabled && canExecute && request.status === 'approved' ? (
                          <Button
                            type="button"
                            size="sm"
                            onClick={() => executeMutation.mutate(request.id)}
                          >
                            Execute simulation
                          </Button>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
            {requestsQuery.data?.next_cursor ? (
              <Button
                type="button"
                variant="outline"
                className="mt-4"
                onClick={() => setCursor(requestsQuery.data?.next_cursor ?? null)}
              >
                Load more
              </Button>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
