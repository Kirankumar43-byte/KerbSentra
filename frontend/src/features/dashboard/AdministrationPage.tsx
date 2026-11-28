import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw, Search, ShieldAlert } from 'lucide-react';
import { useMemo, useState } from 'react';

import { ErrorState, UnavailableState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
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
import { formatApiError } from '@/lib/apiErrors';
import type { SessionView, UserAdminView } from '@/types/api';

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

export function AdministrationPage() {
  const { tokens, user } = useAuth();
  const queryClient = useQueryClient();
  const canWriteUsers = user?.permissions.includes('users.write') ?? false;
  const [userFilter, setUserFilter] = useState('');
  const [sessionFilter, setSessionFilter] = useState('');
  const [auditFilter, setAuditFilter] = useState('');
  const [selectedSession, setSelectedSession] = useState<SessionView | null>(null);
  const [revokeError, setRevokeError] = useState<string | null>(null);
  const [selectedUser, setSelectedUser] = useState<UserAdminView | null>(null);
  const [resetReason, setResetReason] = useState('');
  const [resetRequireMfa, setResetRequireMfa] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const { enabled: demoEnabled } = useDemoMode();

  const usersQuery = useQuery({ queryKey: ['admin', 'users'], queryFn: () => api.users(tokens) });
  const sessionsQuery = useQuery({
    queryKey: ['admin', 'sessions'],
    queryFn: () => api.sessions(tokens),
  });
  const auditQuery = useQuery({
    queryKey: ['admin', 'audit', 'table'],
    queryFn: () => api.audit(tokens, { limit: 100 }),
  });

  const revokeMutation = useMutation({
    mutationFn: (sessionId: string) => api.revokeSession(tokens, sessionId),
    onSuccess: async () => {
      setSelectedSession(null);
      setRevokeError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['admin', 'sessions'] }),
        queryClient.invalidateQueries({ queryKey: ['admin', 'audit'] }),
        queryClient.invalidateQueries({ queryKey: ['admin', 'users'] }),
      ]);
    },
    onError: (error: unknown) => setRevokeError(errorMessage(error)),
  });

  const resetMfaMutation = useMutation({
    mutationFn: (input: { userId: string; reason: string; requireMfa: boolean }) =>
      api.resetUserMfa(tokens, input.userId, {
        reason: input.reason,
        require_mfa: input.requireMfa,
      }),
    onSuccess: async () => {
      setSelectedUser(null);
      setResetReason('');
      setResetRequireMfa(false);
      setResetError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['admin', 'users'] }),
        queryClient.invalidateQueries({ queryKey: ['admin', 'audit'] }),
      ]);
    },
    onError: (error: unknown) => setResetError(formatApiError(error)),
  });

  const userNames = useMemo(
    () => new Map((usersQuery.data ?? []).map((user) => [user.id, user.display_name])),
    [usersQuery.data],
  );

  const filteredUsers = (usersQuery.data ?? []).filter((user) =>
    `${user.display_name} ${user.email} ${user.roles.join(' ')}`
      .toLowerCase()
      .includes(userFilter.toLowerCase()),
  );
  const filteredSessions = (sessionsQuery.data ?? []).filter((session) =>
    `${session.id} ${session.user_id} ${session.ip_address ?? ''} ${session.user_agent ?? ''}`
      .toLowerCase()
      .includes(sessionFilter.toLowerCase()),
  );
  const filteredAudit = (auditQuery.data ?? []).filter((event) =>
    `${event.action} ${event.actor_type} ${event.request_id ?? ''} ${event.source_ip ?? ''}`
      .toLowerCase()
      .includes(auditFilter.toLowerCase()),
  );

  const errors = [usersQuery.error, sessionsQuery.error, auditQuery.error].filter(Boolean);

  const refetchAll = () => {
    void usersQuery.refetch();
    void sessionsQuery.refetch();
    void auditQuery.refetch();
  };

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Administration"
        description="Operators, sessions, and audit records returned by the administration API."
        actions={
          <Button type="button" variant="outline" size="sm" onClick={refetchAll}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {errors.length > 0 ? (
        <ErrorState message={errorMessage(errors[0])} onRetry={refetchAll} />
      ) : null}

      <Card>
        <CardHeader className="gap-3 sm:flex-row sm:items-center sm:justify-between sm:space-y-0">
          <div>
            <CardTitle>Operators</CardTitle>
            <CardDescription>Accounts known to the authentication service.</CardDescription>
          </div>
          <div className="relative w-full sm:max-w-xs">
            <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              value={userFilter}
              onChange={(event) => setUserFilter(event.target.value)}
              placeholder="Search operators"
              aria-label="Search operators"
              className="pl-9"
            />
          </div>
        </CardHeader>
        <CardContent>
          {usersQuery.isPending ? (
            <p className="text-sm text-slate-500">Loading operators…</p>
          ) : filteredUsers.length === 0 ? (
            <UnavailableState title="No matching operators" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Operator</TableHead>
                  <TableHead>Roles</TableHead>
                  <TableHead>MFA</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredUsers.map((user) => (
                  <TableRow key={user.id}>
                    <TableCell>
                      <span className="block font-medium text-slate-100">{user.display_name}</span>
                      <span className="block text-xs text-slate-500">{user.email}</span>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {user.roles.length ? (
                          user.roles.map((role) => (
                            <Badge key={role} variant="neutral" className="text-[11px]">
                              {role}
                            </Badge>
                          ))
                        ) : (
                          <span className="text-xs text-slate-500">None</span>
                        )}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={user.mfa_enabled ? 'success' : 'warning'}>
                          {user.mfa_enabled ? 'Enabled' : 'Off'}
                        </Badge>
                        {user.mfa_required ? <Badge variant="neutral">Required</Badge> : null}
                        {canWriteUsers ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            aria-label={`Reset MFA for ${user.display_name}`}
                            onClick={() => {
                              setResetError(null);
                              setResetReason('');
                              setResetRequireMfa(user.mfa_required);
                              setSelectedUser(user);
                            }}
                          >
                            Reset MFA
                          </Button>
                        ) : null}
                      </div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={user.disabled_at ? 'danger' : 'success'}>
                        {user.disabled_at ? 'Disabled' : 'Active'}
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
        <CardHeader className="gap-3 sm:flex-row sm:items-center sm:justify-between sm:space-y-0">
          <div>
            <CardTitle>Sessions</CardTitle>
            <CardDescription>Refresh token families and revocation state.</CardDescription>
          </div>
          <div className="relative w-full sm:max-w-xs">
            <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              value={sessionFilter}
              onChange={(event) => setSessionFilter(event.target.value)}
              placeholder="Search sessions"
              aria-label="Search sessions"
              className="pl-9"
            />
          </div>
        </CardHeader>
        <CardContent>
          {sessionsQuery.isPending ? (
            <p className="text-sm text-slate-500">Loading sessions…</p>
          ) : filteredSessions.length === 0 ? (
            <UnavailableState title="No matching sessions" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Session</TableHead>
                  <TableHead>Operator</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Expires</TableHead>
                  <TableHead>State</TableHead>
                  <TableHead aria-label="Actions" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredSessions.map((session) => {
                  const revoked = Boolean(session.revoked_at);
                  return (
                    <TableRow key={session.id}>
                      <TableCell className="font-mono text-xs">{session.id.slice(0, 8)}</TableCell>
                      <TableCell>{userNames.get(session.user_id) ?? session.user_id}</TableCell>
                      <TableCell className="text-xs">
                        {session.ip_address ?? 'Unknown IP'}
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {formatTimestamp(session.expires_at)}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            session.reuse_detected_at ? 'danger' : revoked ? 'neutral' : 'success'
                          }
                        >
                          {session.reuse_detected_at
                            ? 'Reuse detected'
                            : revoked
                              ? 'Revoked'
                              : 'Active'}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          type="button"
                          variant="destructive"
                          size="sm"
                          disabled={revoked}
                          onClick={() => {
                            setRevokeError(null);
                            setSelectedSession(session);
                          }}
                        >
                          Revoke
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="gap-3 sm:flex-row sm:items-center sm:justify-between sm:space-y-0">
          <div>
            <CardTitle>Audit log</CardTitle>
            <CardDescription>Latest 100 security-relevant API events.</CardDescription>
          </div>
          <div className="relative w-full sm:max-w-xs">
            <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              value={auditFilter}
              onChange={(event) => setAuditFilter(event.target.value)}
              placeholder="Search audit log"
              aria-label="Search audit log"
              className="pl-9"
            />
          </div>
        </CardHeader>
        <CardContent>
          {auditQuery.isPending ? (
            <p className="text-sm text-slate-500">Loading audit log…</p>
          ) : filteredAudit.length === 0 ? (
            <UnavailableState title="No matching audit events" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Action</TableHead>
                  <TableHead>Actor</TableHead>
                  <TableHead>Source IP</TableHead>
                  <TableHead>Request ID</TableHead>
                  <TableHead>When</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredAudit.map((event) => (
                  <TableRow key={event.id}>
                    <TableCell className="font-medium">{event.action}</TableCell>
                    <TableCell>
                      {event.actor_user_id
                        ? (userNames.get(event.actor_user_id) ?? event.actor_user_id)
                        : event.actor_type}
                    </TableCell>
                    <TableCell className="text-xs">{event.source_ip ?? '—'}</TableCell>
                    <TableCell className="font-mono text-xs text-slate-400">
                      {event.request_id?.slice(0, 8) ?? '—'}
                    </TableCell>
                    <TableCell className="text-xs text-slate-400">
                      {formatTimestamp(event.created_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={Boolean(selectedSession)}
        onOpenChange={(open) => {
          if (!open) {
            setSelectedSession(null);
            setRevokeError(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-red-300" />
              Revoke session
            </DialogTitle>
            <DialogDescription>
              This invalidates refresh token family{' '}
              <span className="font-mono text-slate-200">
                {selectedSession?.family_id.slice(0, 8)}
              </span>
              . The operator will need to sign in again.
            </DialogDescription>
          </DialogHeader>
          {revokeError ? <ErrorState message={revokeError} /> : null}
          <DialogFooter className="mt-4 flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setSelectedSession(null)}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={revokeMutation.isPending}
              onClick={() => {
                if (selectedSession) {
                  revokeMutation.mutate(selectedSession.id);
                }
              }}
            >
              {revokeMutation.isPending ? 'Revoking…' : 'Revoke session'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={Boolean(selectedUser)}
        onOpenChange={(open) => {
          if (!open) {
            setSelectedUser(null);
            setResetError(null);
            setResetRequireMfa(false);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-amber-300" />
              Reset operator MFA
            </DialogTitle>
            <DialogDescription>
              This requires users.write and is recorded in the audit log. The operator will need to
              enroll again.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <label htmlFor="mfa-reset-reason" className="text-sm text-slate-300">
              Reason
            </label>
            <Input
              id="mfa-reset-reason"
              value={resetReason}
              onChange={(event) => setResetReason(event.target.value)}
              placeholder="Lost authenticator"
            />
          </div>
          <label
            htmlFor="mfa-reset-require"
            className="flex items-center gap-2 text-sm text-slate-300"
          >
            <input
              id="mfa-reset-require"
              type="checkbox"
              checked={resetRequireMfa}
              onChange={(event) => setResetRequireMfa(event.target.checked)}
              className="h-4 w-4 accent-amber-400"
            />
            Require MFA after reset
          </label>
          {resetError ? <ErrorState message={resetError} /> : null}
          <DialogFooter className="mt-4 flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setSelectedUser(null)}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={!resetReason.trim() || resetMfaMutation.isPending}
              onClick={() => {
                if (selectedUser) {
                  resetMfaMutation.mutate({
                    userId: selectedUser.id,
                    reason: resetReason.trim(),
                    requireMfa: resetRequireMfa,
                  });
                }
              }}
            >
              {resetMfaMutation.isPending ? 'Resetting…' : 'Reset MFA'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
