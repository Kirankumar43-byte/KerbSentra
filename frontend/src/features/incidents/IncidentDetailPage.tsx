import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { useParams } from 'react-router-dom';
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
import { useAuth } from '@/hooks/useAuth';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';
import type {
  EvidenceUploadPayload,
  IncidentEventRelation,
  IncidentStatus,
  ResponseApprovalStatus,
} from '@/types/api';

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function statusVariant(status: IncidentStatus): 'neutral' | 'warning' | 'success' {
  if (status === 'investigating') {
    return 'warning';
  }
  if (status === 'contained_simulated' || status === 'closed') {
    return 'success';
  }
  return 'neutral';
}

function severityVariant(severity: string): 'neutral' | 'warning' | 'danger' {
  if (severity === 'high' || severity === 'critical') {
    return 'danger';
  }
  return severity === 'medium' ? 'warning' : 'neutral';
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

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () =>
      resolve(typeof reader.result === 'string' ? (reader.result.split(',')[1] ?? '') : '');
    reader.onerror = () => reject(new Error('the evidence file could not be read'));
    reader.readAsDataURL(file);
  });
}

function downloadBase64(filename: string, mimeType: string, contentBase64: string): void {
  const binary = atob(contentBase64);
  const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: mimeType }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

type ResponseTargetType = 'identity' | 'asset' | 'ip_address' | 'session';

export function IncidentDetailPage() {
  const { incidentId = '' } = useParams<{ incidentId: string }>();
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canWrite = user?.permissions.includes('incidents.write') ?? false;
  const canEvidenceWrite = user?.permissions.includes('evidence.write') ?? false;
  const canRequest = user?.permissions.includes('response.request') ?? false;
  const canApprove = user?.permissions.includes('response.approve') ?? false;
  const canExecute = user?.permissions.includes('response.execute') ?? false;
  const { enabled: demoEnabled } = useDemoMode();

  const [transitionStatus, setTransitionStatus] = useState<IncidentStatus>('investigating');
  const [transitionSummary, setTransitionSummary] = useState('');
  const [noteBody, setNoteBody] = useState('');
  const [eventRelation, setEventRelation] = useState<IncidentEventRelation>('analyst_added');
  const [eventSourceType, setEventSourceType] = useState<'alert' | 'event'>('event');
  const [eventSourceId, setEventSourceId] = useState('');
  const [evidenceEventId, setEvidenceEventId] = useState('');
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);
  const [evidenceDataClass, setEvidenceDataClass] =
    useState<EvidenceUploadPayload['data_class']>('lab_live');
  const [evidenceNote, setEvidenceNote] = useState('');
  const [playbookId, setPlaybookId] = useState('');
  const [targetType, setTargetType] = useState<ResponseTargetType>('identity');
  const [targetIdentifier, setTargetIdentifier] = useState('');
  const [environmentName, setEnvironmentName] = useState('local-simulation');
  const [requestReason, setRequestReason] = useState('');
  const [executionResult, setExecutionResult] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId],
    queryFn: () => api.incidentDetail(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const timelineQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId, 'timeline'],
    queryFn: () => api.incidentTimeline(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const reportQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId, 'report'],
    queryFn: () => api.incidentReport(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const notesQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId, 'notes'],
    queryFn: () => api.incidentNotes(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const eventsQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId, 'events'],
    queryFn: () => api.incidentEvents(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const evidenceQuery = useQuery({
    queryKey: ['phase9', 'incident', incidentId, 'evidence'],
    queryFn: () => api.incidentEvidence(tokens, incidentId),
    enabled: Boolean(incidentId),
  });
  const playbooksQuery = useQuery({
    queryKey: ['phase9', 'playbooks'],
    queryFn: () => api.playbooks(tokens),
  });
  const requestsQuery = useQuery({
    queryKey: ['phase9', 'response-requests', incidentId],
    queryFn: () => api.responseRequests(tokens, { incident_id: incidentId, limit: 100 }),
    enabled: Boolean(incidentId),
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase9', 'incident', incidentId] });
    void queryClient.invalidateQueries({ queryKey: ['phase9', 'response-requests', incidentId] });
  };

  const transitionMutation = useMutation({
    mutationFn: () =>
      api.transitionIncident(tokens, incidentId, {
        status: transitionStatus,
        summary: transitionSummary.trim() || null,
      }),
    onSuccess: () => {
      setTransitionSummary('');
      refreshAll();
    },
  });
  const noteMutation = useMutation({
    mutationFn: () => api.addIncidentNote(tokens, incidentId, { body: noteBody.trim() }),
    onSuccess: () => {
      setNoteBody('');
      refreshAll();
    },
  });
  const eventMutation = useMutation({
    mutationFn: () =>
      api.addIncidentEvent(tokens, incidentId, {
        relation: eventRelation,
        ...(eventSourceType === 'alert'
          ? { alert_id: eventSourceId.trim() }
          : { normalized_event_id: eventSourceId.trim() }),
      }),
    onSuccess: () => {
      setEventSourceId('');
      refreshAll();
    },
  });
  const collectMutation = useMutation({
    mutationFn: () => api.collectEventEvidence(tokens, incidentId, evidenceEventId.trim()),
    onSuccess: () => {
      setEvidenceEventId('');
      refreshAll();
    },
  });
  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!evidenceFile) {
        throw new Error('Select an evidence file.');
      }
      const contentBase64 = await fileToBase64(evidenceFile);
      return api.uploadEvidence(tokens, incidentId, {
        content_base64: contentBase64,
        filename: evidenceFile.name,
        mime_type: evidenceFile.type || 'application/octet-stream',
        data_class: evidenceDataClass,
        note: evidenceNote.trim() || null,
      });
    },
    onSuccess: () => {
      setEvidenceFile(null);
      setEvidenceNote('');
      refreshAll();
    },
  });
  const verifyMutation = useMutation({
    mutationFn: (evidenceId: string) => api.verifyEvidence(tokens, evidenceId),
    onSuccess: refreshAll,
  });
  const custodyMutation = useMutation({
    mutationFn: (evidenceId: string) => api.evidenceCustody(tokens, evidenceId),
  });
  const downloadMutation = useMutation({
    mutationFn: (evidenceId: string) => api.evidenceDownload(tokens, evidenceId),
    onSuccess: (download) =>
      downloadBase64(download.filename, download.mime_type, download.content_base64),
  });
  const requestMutation = useMutation({
    mutationFn: () =>
      api.createResponseRequest(tokens, {
        incident_id: incidentId,
        playbook_id: playbookId,
        target_type: targetType,
        target_identifier: targetIdentifier.trim(),
        environment_name: environmentName.trim(),
        reason: requestReason.trim(),
      }),
    onSuccess: () => {
      setTargetIdentifier('');
      setRequestReason('');
      refreshAll();
    },
  });
  const decisionMutation = useMutation({
    mutationFn: (input: { approvalId: string; decision: 'approve' | 'reject' }) =>
      api.decideResponseRequest(tokens, input.approvalId, { decision: input.decision }),
    onSuccess: refreshAll,
  });
  const executeMutation = useMutation({
    mutationFn: (approvalId: string) => api.executeResponse(tokens, approvalId),
    onSuccess: (execution) => {
      setExecutionResult(
        `${execution.status}: ${JSON.stringify(execution.result)}` +
          (execution.limitations.length ? ` ${execution.limitations.join(' ')}` : ''),
      );
      refreshAll();
    },
  });

  const mutationError = [
    transitionMutation,
    noteMutation,
    eventMutation,
    collectMutation,
    uploadMutation,
    verifyMutation,
    custodyMutation,
    downloadMutation,
    requestMutation,
    decisionMutation,
    executeMutation,
  ].find((mutation) => mutation.isError)?.error;

  const incident = detailQuery.data;
  const timeline = timelineQuery.data?.items ?? [];
  const notes = notesQuery.data ?? [];
  const events = eventsQuery.data ?? [];
  const evidence = evidenceQuery.data?.items ?? [];
  const playbooks = playbooksQuery.data?.items ?? [];
  const requests = requestsQuery.data?.items ?? [];

  const submitTransition = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    transitionMutation.mutate();
  };
  const submitNote = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (noteBody.trim()) {
      noteMutation.mutate();
    }
  };
  const submitEvent = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (eventSourceId.trim()) {
      eventMutation.mutate();
    }
  };
  const submitEvidence = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    uploadMutation.mutate();
  };
  const submitRequest = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!playbookId || !targetIdentifier.trim() || !requestReason.trim()) {
      return;
    }
    requestMutation.mutate();
  };

  if (!incidentId) {
    return (
      <UnavailableState title="No incident selected" reason="Open an incident from the queue." />
    );
  }
  if (detailQuery.error) {
    return (
      <ErrorState
        message={errorMessage(detailQuery.error)}
        onRetry={() => void detailQuery.refetch()}
      />
    );
  }
  if (detailQuery.isPending || !incident) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title={incident.title}
        description={`Incident ${incident.id} · opened ${formatTimestamp(incident.created_at)}`}
        actions={
          <>
            <Badge variant={severityVariant(incident.severity)}>{incident.severity}</Badge>
            <Badge variant={statusVariant(incident.status)}>{incident.status}</Badge>
          </>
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

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Incident summary</CardTitle>
            <CardDescription>Source references and closure details.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-300">
            <p>Opened by: {incident.opened_by ?? 'unknown'}</p>
            <p>Assigned to: {incident.assigned_to ?? 'unassigned'}</p>
            <p>Alert IDs: {incident.alert_ids.join(', ') || 'none'}</p>
            <p>Normalized event IDs: {incident.normalized_event_ids.join(', ') || 'none'}</p>
            <p>Closure summary: {incident.closure_summary ?? 'not closed'}</p>
            {reportQuery.data?.limitations.length ? (
              <p>Report limitations: {reportQuery.data.limitations.join(' ')}</p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Workflow actions</CardTitle>
            <CardDescription>
              Record notes, link sources, and transition the incident.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {canWrite ? (
              <>
                <form
                  onSubmit={submitTransition}
                  className="grid gap-2 sm:grid-cols-[1fr_2fr_auto] sm:items-end"
                >
                  <div className="space-y-1">
                    <Label htmlFor="incident-transition-status">Status</Label>
                    <select
                      id="incident-transition-status"
                      className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                      value={transitionStatus}
                      onChange={(event) =>
                        setTransitionStatus(event.target.value as IncidentStatus)
                      }
                    >
                      <option value="new">new</option>
                      <option value="investigating">investigating</option>
                      <option value="contained_simulated">contained_simulated</option>
                      <option value="closed">closed</option>
                    </select>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="incident-transition-summary">Summary</Label>
                    <Input
                      id="incident-transition-summary"
                      value={transitionSummary}
                      onChange={(event) => setTransitionSummary(event.target.value)}
                    />
                  </div>
                  <Button type="submit" disabled={transitionMutation.isPending}>
                    Apply transition
                  </Button>
                </form>
                <form
                  onSubmit={submitNote}
                  className="grid gap-2 sm:grid-cols-[3fr_auto] sm:items-end"
                >
                  <div className="space-y-1">
                    <Label htmlFor="incident-note">Investigation note</Label>
                    <Input
                      id="incident-note"
                      value={noteBody}
                      onChange={(event) => setNoteBody(event.target.value)}
                    />
                  </div>
                  <Button type="submit" disabled={noteMutation.isPending}>
                    Add note
                  </Button>
                </form>
                <form
                  onSubmit={submitEvent}
                  className="grid gap-2 md:grid-cols-[1fr_1fr_2fr_auto] md:items-end"
                >
                  <div className="space-y-1">
                    <Label htmlFor="incident-event-relation">Relation</Label>
                    <select
                      id="incident-event-relation"
                      className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                      value={eventRelation}
                      onChange={(event) =>
                        setEventRelation(event.target.value as IncidentEventRelation)
                      }
                    >
                      <option value="trigger">trigger</option>
                      <option value="context">context</option>
                      <option value="analyst_added">analyst_added</option>
                    </select>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="incident-event-source-type">Source type</Label>
                    <select
                      id="incident-event-source-type"
                      className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                      value={eventSourceType}
                      onChange={(event) =>
                        setEventSourceType(event.target.value as 'alert' | 'event')
                      }
                    >
                      <option value="alert">Alert</option>
                      <option value="event">Event</option>
                    </select>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="incident-event-source-id">Source ID</Label>
                    <Input
                      id="incident-event-source-id"
                      value={eventSourceId}
                      onChange={(event) => setEventSourceId(event.target.value)}
                      placeholder="UUID"
                    />
                  </div>
                  <Button type="submit" disabled={eventMutation.isPending}>
                    Link source
                  </Button>
                </form>
              </>
            ) : (
              <UnavailableState
                title="Read-only incident"
                reason="Your role does not include incidents.write."
              />
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Timeline</CardTitle>
          <CardDescription>
            Audited incident, source, note, evidence, transition, and response events.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {timelineQuery.error ? (
            <ErrorState message={errorMessage(timelineQuery.error)} />
          ) : timeline.length === 0 ? (
            <UnavailableState title="No timeline entries" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>At</TableHead>
                  <TableHead>Kind</TableHead>
                  <TableHead>Summary</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {timeline.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>{formatTimestamp(item.at)}</TableCell>
                    <TableCell>{item.kind}</TableCell>
                    <TableCell>{item.summary}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Notes</CardTitle>
          </CardHeader>
          <CardContent>
            {notes.length === 0 ? (
              <UnavailableState title="No notes" reason="Add an investigation note above." />
            ) : (
              <ul className="space-y-2 text-sm text-slate-300">
                {notes.map((note) => (
                  <li key={note.id} className="rounded-md border border-ink-700 p-3">
                    <p>{note.body}</p>
                    <p className="pt-1 text-xs text-slate-500">
                      {note.author_user_id ?? 'unknown'} · {formatTimestamp(note.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Linked sources</CardTitle>
          </CardHeader>
          <CardContent>
            {events.length === 0 ? (
              <UnavailableState title="No linked sources" />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Relation</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead>Added</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {events.map((event) => (
                    <TableRow key={event.id}>
                      <TableCell>{event.relation}</TableCell>
                      <TableCell className="font-mono text-xs">
                        {event.alert_id ?? event.normalized_event_id}
                      </TableCell>
                      <TableCell>{formatTimestamp(event.created_at)}</TableCell>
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
          <CardTitle>Evidence custody</CardTitle>
          <CardDescription>
            Collect canonical event bytes or upload a file. Integrity and custody are recorded for
            every item.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {canEvidenceWrite ? (
            <>
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  if (evidenceEventId.trim()) {
                    collectMutation.mutate();
                  }
                }}
                className="grid gap-2 md:grid-cols-[3fr_auto] md:items-end"
              >
                <div className="space-y-1">
                  <Label htmlFor="collect-evidence-event">Normalized event ID</Label>
                  <Input
                    id="collect-evidence-event"
                    value={evidenceEventId}
                    onChange={(event) => setEvidenceEventId(event.target.value)}
                    placeholder="UUID"
                  />
                </div>
                <Button type="submit" disabled={collectMutation.isPending}>
                  Collect event evidence
                </Button>
              </form>
              <form
                onSubmit={submitEvidence}
                className="grid gap-2 lg:grid-cols-[2fr_1fr_1fr_2fr_auto] lg:items-end"
              >
                <div className="space-y-1">
                  <Label htmlFor="evidence-file">Evidence file</Label>
                  <Input
                    id="evidence-file"
                    type="file"
                    onChange={(event) => setEvidenceFile(event.target.files?.[0] ?? null)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="evidence-data-class">Data class</Label>
                  <select
                    id="evidence-data-class"
                    className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
                    value={evidenceDataClass}
                    onChange={(event) =>
                      setEvidenceDataClass(
                        event.target.value as EvidenceUploadPayload['data_class'],
                      )
                    }
                  >
                    <option value="lab_live">lab_live</option>
                    <option value="synthetic_fixture">synthetic_fixture</option>
                    <option value="demo">demo</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="evidence-note">Note</Label>
                  <Input
                    id="evidence-note"
                    value={evidenceNote}
                    onChange={(event) => setEvidenceNote(event.target.value)}
                  />
                </div>
                <div className="text-xs text-slate-500">
                  Allowed extensions and MIME types are enforced by the API.
                </div>
                <Button type="submit" disabled={uploadMutation.isPending}>
                  Upload evidence
                </Button>
              </form>
            </>
          ) : (
            <UnavailableState
              title="Evidence is read-only"
              reason="Your role does not include evidence.write."
            />
          )}

          {evidenceQuery.error ? (
            <ErrorState message={errorMessage(evidenceQuery.error)} />
          ) : evidence.length === 0 ? (
            <UnavailableState
              title="No evidence"
              reason="Evidence linked to this incident appears here."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>SHA-256</TableHead>
                  <TableHead>Size</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {evidence.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>
                      <span className="block text-slate-100">
                        {item.original_filename ?? item.source_identifier}
                      </span>
                      <span className="block font-mono text-xs text-slate-500">{item.id}</span>
                    </TableCell>
                    <TableCell>
                      {item.source_type} · {item.data_class}
                    </TableCell>
                    <TableCell className="font-mono text-xs">{item.sha256.slice(0, 16)}…</TableCell>
                    <TableCell>{item.byte_size} bytes</TableCell>
                    <TableCell className="space-x-2 text-right">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => verifyMutation.mutate(item.id)}
                      >
                        Verify
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => custodyMutation.mutate(item.id)}
                      >
                        Custody
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => downloadMutation.mutate(item.id)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
          {custodyMutation.data ? (
            <Card>
              <CardHeader>
                <CardTitle>Custody chain</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-slate-300">
                {custodyMutation.data.items.length ? (
                  custodyMutation.data.items.map((entry) => (
                    <p key={entry.id}>
                      {entry.action} · {formatTimestamp(entry.at)} · {entry.sha256 ?? 'no hash'}
                    </p>
                  ))
                ) : (
                  <p>No custody entries returned.</p>
                )}
              </CardContent>
            </Card>
          ) : null}
          {verifyMutation.data ? (
            <p className="text-sm text-slate-300" data-testid="verification-result">
              Integrity check: {verifyMutation.data.matched ? 'matched' : 'mismatch'}
            </p>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Simulation response</CardTitle>
          <CardDescription>
            Response actions are simulated only. Approval and execution remain separate audited
            steps.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {canRequest ? (
            <form
              onSubmit={submitRequest}
              className="grid gap-2 md:grid-cols-[2fr_1fr_2fr_1fr_2fr_auto] md:items-end"
            >
              <div className="space-y-1">
                <Label htmlFor="response-playbook">Playbook</Label>
                <select
                  id="response-playbook"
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
                <Label htmlFor="response-target-type">Target type</Label>
                <select
                  id="response-target-type"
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
                <Label htmlFor="response-target">Target identifier</Label>
                <Input
                  id="response-target"
                  value={targetIdentifier}
                  onChange={(event) => setTargetIdentifier(event.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-environment">Environment</Label>
                <Input
                  id="response-environment"
                  value={environmentName}
                  onChange={(event) => setEnvironmentName(event.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="response-reason">Reason</Label>
                <Input
                  id="response-reason"
                  value={requestReason}
                  onChange={(event) => setRequestReason(event.target.value)}
                />
              </div>
              <Button type="submit" disabled={requestMutation.isPending}>
                Request
              </Button>
            </form>
          ) : (
            <UnavailableState
              title="Response requests unavailable"
              reason="Your role does not include response.request."
            />
          )}

          {requestsQuery.error ? (
            <ErrorState message={errorMessage(requestsQuery.error)} />
          ) : requests.length === 0 ? (
            <UnavailableState title="No response requests" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Request</TableHead>
                  <TableHead>Target</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Expires</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {requests.map((request) => (
                  <TableRow key={request.id}>
                    <TableCell>
                      <span className="block font-mono text-xs">{request.id}</span>
                      <span className="block text-xs text-slate-500">{request.playbook_id}</span>
                    </TableCell>
                    <TableCell>
                      {request.target_type}: {request.target_identifier}
                    </TableCell>
                    <TableCell>
                      <Badge variant={approvalVariant(request.status)}>{request.status}</Badge>
                    </TableCell>
                    <TableCell>{formatTimestamp(request.expires_at)}</TableCell>
                    <TableCell className="space-x-2 text-right">
                      {canApprove && request.status === 'pending' ? (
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
                      {canExecute && request.status === 'approved' ? (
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
        </CardContent>
      </Card>
    </>
  );
}
