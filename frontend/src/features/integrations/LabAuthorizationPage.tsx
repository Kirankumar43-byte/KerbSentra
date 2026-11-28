import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw, ShieldCheck } from 'lucide-react';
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
import { demoLabAuthorizations } from '@/data/demoData';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';
import type { LabSourceType } from '@/types/api';

const sourceTypes: LabSourceType[] = ['windows_event_log', 'sysmon', 'wazuh'];

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

function localInputValue(date: Date): string {
  const offsetMs = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

function parseList(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function LabAuthorizationPage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const queryClient = useQueryClient();
  const canAuthorize = Boolean(user?.permissions.includes('lab.authorize'));
  const [labName, setLabName] = useState('');
  const [authorizedBy, setAuthorizedBy] = useState('');
  const [domains, setDomains] = useState('');
  const [hosts, setHosts] = useState('');
  const [selectedSources, setSelectedSources] = useState<LabSourceType[]>(['wazuh']);
  const [startsAt, setStartsAt] = useState(() => localInputValue(new Date()));
  const [expiresAt, setExpiresAt] = useState(() =>
    localInputValue(new Date(Date.now() + 60 * 60 * 1000)),
  );
  const [notes, setNotes] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  const statusQuery = useQuery({
    enabled: !demoEnabled,
    queryKey: ['phase6', 'lab', 'status'],
    queryFn: () => api.labStatus(tokens),
  });
  const authorizationsQuery = useQuery({
    enabled: !demoEnabled,
    queryKey: ['phase6', 'lab', 'authorizations'],
    queryFn: () => api.labAuthorizations(tokens),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['phase6', 'lab', 'status'] });
    void queryClient.invalidateQueries({ queryKey: ['phase6', 'lab', 'authorizations'] });
  };

  const create = useMutation({
    mutationFn: () => {
      const starts = new Date(startsAt);
      const expires = new Date(expiresAt);
      return api.createLabAuthorization(tokens, {
        lab_name: labName.trim(),
        authorized_by: authorizedBy.trim(),
        scope: {
          domains: parseList(domains),
          hosts: parseList(hosts),
          source_types: selectedSources,
        },
        starts_at: starts.toISOString(),
        expires_at: expires.toISOString(),
        notes: notes.trim() || null,
      });
    },
    onSuccess: () => {
      setFormError(null);
      setLabName('');
      setAuthorizedBy('');
      invalidate();
    },
  });
  const revoke = useMutation({
    mutationFn: (authorizationId: string) => api.revokeLabAuthorization(tokens, authorizationId),
    onSuccess: invalidate,
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const starts = new Date(startsAt);
    const expires = new Date(expiresAt);
    if (Number.isNaN(starts.getTime()) || Number.isNaN(expires.getTime())) {
      setFormError('Enter valid start and expiry timestamps.');
      return;
    }
    if (expires <= starts) {
      setFormError('Expiry must be later than the start time.');
      return;
    }
    if (labName.trim().length < 2 || authorizedBy.trim().length < 2) {
      setFormError('Lab name and authorizer are required.');
      return;
    }
    create.mutate();
  };

  const queryError = statusQuery.error ?? authorizationsQuery.error;
  const items = demoEnabled
    ? demoLabAuthorizations.map((l) => ({
        id: l.id,
        lab_name: l.lab_name,
        status: l.status,
        is_current: true,
        expires_at: l.expires,
      }))
    : (authorizationsQuery.data?.items ?? []);

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Lab Authorization"
        description="Record explicit, time-bounded authorization for isolated lab telemetry. Lab-live ingestion is blocked until a current authorization exists."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              void statusQuery.refetch();
              void authorizationsQuery.refetch();
            }}
            disabled={statusQuery.isFetching || authorizationsQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {queryError ? (
        <ErrorState
          message={errorMessage(queryError)}
          onRetry={() => {
            void statusQuery.refetch();
            void authorizationsQuery.refetch();
          }}
        />
      ) : null}
      {formError ? <ErrorState message={formError} /> : null}
      {create.error ? <ErrorState message={errorMessage(create.error)} /> : null}
      {revoke.error ? <ErrorState message={errorMessage(revoke.error)} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>Current authorization</CardTitle>
          <CardDescription>Status is returned by GET /api/v1/lab/status.</CardDescription>
        </CardHeader>
        <CardContent>
          {statusQuery.isPending ? (
            <Skeleton className="h-20 w-full" />
          ) : statusQuery.data?.current_authorization ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  variant={statusQuery.data.lab_live_ingestion_allowed ? 'success' : 'warning'}
                >
                  {statusQuery.data.lab_live_ingestion_allowed
                    ? 'Lab-live allowed'
                    : 'Lab-live blocked'}
                </Badge>
                <Badge variant="neutral">{statusQuery.data.current_authorization.status}</Badge>
              </div>
              <p className="text-sm text-slate-300">
                {statusQuery.data.current_authorization.lab_name} — authorized by{' '}
                {statusQuery.data.current_authorization.authorized_by}
              </p>
              <p className="text-xs text-slate-400">
                Valid until {formatTimestamp(statusQuery.data.current_authorization.expires_at)}
              </p>
            </div>
          ) : (
            <UnavailableState
              title="No current lab authorization"
              reason="Lab-live telemetry is blocked until an authorized operator creates a current authorization."
              icon={<ShieldCheck className="h-6 w-6" />}
            />
          )}
          <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-400">
            {(statusQuery.data?.limitations ?? []).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Create authorization</CardTitle>
            <CardDescription>
              Requires the lab.authorize permission. The action is audited by the API.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!canAuthorize ? (
              <UnavailableState
                title="Permission required"
                reason="Your account does not have lab.authorize."
              />
            ) : (
              <form className="space-y-4" onSubmit={submit}>
                <div className="space-y-2">
                  <Label htmlFor="lab-name">Lab name</Label>
                  <Input
                    id="lab-name"
                    value={labName}
                    onChange={(event) => setLabName(event.target.value)}
                    placeholder="Isolated AD Lab"
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="authorized-by">Authorized by</Label>
                  <Input
                    id="authorized-by"
                    value={authorizedBy}
                    onChange={(event) => setAuthorizedBy(event.target.value)}
                    placeholder="Lab owner"
                  />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="lab-domains">Domains (comma separated)</Label>
                    <Input
                      id="lab-domains"
                      value={domains}
                      onChange={(event) => setDomains(event.target.value)}
                      placeholder="lab.example"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="lab-hosts">Hosts (comma separated)</Label>
                    <Input
                      id="lab-hosts"
                      value={hosts}
                      onChange={(event) => setHosts(event.target.value)}
                      placeholder="LAB-WIN-01"
                    />
                  </div>
                </div>
                <fieldset className="space-y-2">
                  <legend className="text-sm font-medium text-slate-200">Source types</legend>
                  {sourceTypes.map((sourceType) => (
                    <label
                      key={sourceType}
                      className="flex items-center gap-2 text-sm text-slate-300"
                    >
                      <input
                        type="checkbox"
                        checked={selectedSources.includes(sourceType)}
                        onChange={(event) =>
                          setSelectedSources((current) =>
                            event.target.checked
                              ? [...current, sourceType]
                              : current.filter((item) => item !== sourceType),
                          )
                        }
                      />
                      {sourceType}
                    </label>
                  ))}
                </fieldset>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="lab-starts-at">Starts at</Label>
                    <Input
                      id="lab-starts-at"
                      type="datetime-local"
                      value={startsAt}
                      onChange={(event) => setStartsAt(event.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="lab-expires-at">Expires at</Label>
                    <Input
                      id="lab-expires-at"
                      type="datetime-local"
                      value={expiresAt}
                      onChange={(event) => setExpiresAt(event.target.value)}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="lab-notes">Notes</Label>
                  <Input
                    id="lab-notes"
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                  />
                </div>
                <Button type="submit" disabled={create.isPending}>
                  Create authorization
                </Button>
              </form>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Authorization history</CardTitle>
            <CardDescription>Records returned by GET /api/v1/lab/authorizations.</CardDescription>
          </CardHeader>
          <CardContent>
            {authorizationsQuery.isPending ? (
              <Skeleton className="h-32 w-full" />
            ) : items.length === 0 ? (
              <UnavailableState
                title="No authorizations recorded"
                reason="Create an authorization to enable lab-live telemetry."
              />
            ) : (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Lab</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Expires</TableHead>
                      <TableHead>Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {items.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-medium">{item.lab_name}</TableCell>
                        <TableCell>
                          <Badge variant={item.is_current ? 'success' : 'neutral'}>
                            {item.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-xs text-slate-400">
                          {formatTimestamp(item.expires_at)}
                        </TableCell>
                        <TableCell>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={
                              !canAuthorize || item.status === 'revoked' || revoke.isPending
                            }
                            onClick={() => revoke.mutate(item.id)}
                          >
                            Revoke
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
