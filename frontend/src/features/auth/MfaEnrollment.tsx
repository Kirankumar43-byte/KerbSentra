import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { MfaRecovery } from '@/features/auth/MfaRecovery';
import { useAuth } from '@/hooks/useAuth';
import { formatApiError } from '@/lib/apiErrors';
import type { MfaEnrollResponse, MfaStatus } from '@/types/api';

export function MfaEnrollment() {
  const auth = useAuth();
  const queryClient = useQueryClient();
  const statusQuery = useQuery({
    queryKey: ['auth', 'mfa', 'status'],
    queryFn: () => auth.mfa.status(),
    retry: false,
  });
  const [enrollment, setEnrollment] = useState<MfaEnrollResponse | null>(null);
  const [enrollPassword, setEnrollPassword] = useState('');
  const [activationCode, setActivationCode] = useState('');
  const [disablePassword, setDisablePassword] = useState('');
  const [disableCode, setDisableCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const status: MfaStatus | undefined = statusQuery.data;
  const refreshStatus = () => {
    void queryClient.invalidateQueries({ queryKey: ['auth', 'mfa', 'status'] });
    void auth.refresh();
  };

  const enroll = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const result = await auth.mfa.enroll(
        enrollPassword ? { password: enrollPassword } : undefined,
      );
      setEnrollment(result);
      setEnrollPassword('');
      void queryClient.invalidateQueries({ queryKey: ['auth', 'mfa', 'status'] });
    } catch (enrollError) {
      setError(formatApiError(enrollError));
    } finally {
      setBusy(false);
    }
  };

  const activate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!activationCode.trim()) {
      setError('Enter the six-digit code from your authenticator.');
      return;
    }
    setBusy(true);
    try {
      await auth.mfa.activate(activationCode.trim());
      setActivationCode('');
      setEnrollment(null);
      refreshStatus();
    } catch (activateError) {
      setError(formatApiError(activateError));
    } finally {
      setBusy(false);
    }
  };

  const disable = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!disablePassword || !disableCode.trim()) {
      setError('Enter your password and an authenticator code to disable MFA.');
      return;
    }
    setBusy(true);
    try {
      await auth.mfa.disable({ password: disablePassword, code: disableCode.trim() });
      setDisablePassword('');
      setDisableCode('');
      refreshStatus();
    } catch (disableError) {
      setError(formatApiError(disableError));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Multi-factor authentication</CardTitle>
        <CardDescription>
          Optional TOTP protection with single-use recovery codes. Your backend remains the
          authority for enforcement.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {statusQuery.error ? (
          <Alert className="border-red-500/40 bg-red-500/10 text-red-200">
            {formatApiError(statusQuery.error)}
          </Alert>
        ) : null}
        {status ? (
          <div className="flex flex-wrap gap-2">
            <Badge variant={status.enabled ? 'success' : 'neutral'}>
              {status.enabled ? 'Enabled' : 'Not enabled'}
            </Badge>
            {status.required ? <Badge variant="warning">Required by administrator</Badge> : null}
            {status.pending ? <Badge variant="warning">Pending activation</Badge> : null}
            <Badge variant="neutral">{status.recovery_codes_remaining} recovery codes</Badge>
          </div>
        ) : (
          <p className="text-sm text-slate-500">Loading MFA status…</p>
        )}
        {error ? (
          <Alert
            data-testid="mfa-settings-error"
            className="border-red-500/40 bg-red-500/10 text-red-200"
          >
            {error}
          </Alert>
        ) : null}

        {status && !status.enabled && !enrollment ? (
          <form onSubmit={(event) => void enroll(event)} className="space-y-3" noValidate>
            <div className="space-y-2">
              <Label htmlFor="mfa-enroll-password">Confirm password (optional)</Label>
              <Input
                id="mfa-enroll-password"
                type="password"
                value={enrollPassword}
                onChange={(event) => setEnrollPassword(event.target.value)}
                autoComplete="current-password"
              />
            </div>
            <Button type="submit" disabled={busy}>
              {busy ? 'Starting enrollment' : 'Set up multi-factor authentication'}
            </Button>
          </form>
        ) : null}

        {enrollment ? (
          <div className="space-y-4">
            <div className="space-y-2 rounded-lg border border-ink-700 bg-ink-950/60 p-3">
              <p className="text-xs font-semibold tracking-wide text-slate-400 uppercase">
                One-time enrollment secret
              </p>
              <p className="break-all font-mono text-xs text-slate-200" data-testid="mfa-secret">
                {enrollment.secret}
              </p>
              <p className="break-all font-mono text-[11px] text-slate-500">{enrollment.uri}</p>
            </div>
            <form onSubmit={(event) => void activate(event)} className="space-y-3" noValidate>
              <div className="space-y-2">
                <Label htmlFor="mfa-activation-code">Authenticator code</Label>
                <Input
                  id="mfa-activation-code"
                  value={activationCode}
                  onChange={(event) => setActivationCode(event.target.value)}
                  autoComplete="one-time-code"
                  placeholder="000000"
                />
              </div>
              <Button type="submit" disabled={busy}>
                {busy ? 'Activating' : 'Activate MFA'}
              </Button>
            </form>
            <MfaRecovery recoveryCodes={enrollment.recovery_codes} />
          </div>
        ) : null}

        {status?.enabled ? (
          <div className="space-y-4">
            <form onSubmit={(event) => void disable(event)} className="space-y-3" noValidate>
              <div className="space-y-2">
                <Label htmlFor="mfa-disable-password">Password</Label>
                <Input
                  id="mfa-disable-password"
                  type="password"
                  value={disablePassword}
                  onChange={(event) => setDisablePassword(event.target.value)}
                  autoComplete="current-password"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="mfa-disable-code">Authenticator code</Label>
                <Input
                  id="mfa-disable-code"
                  value={disableCode}
                  onChange={(event) => setDisableCode(event.target.value)}
                  autoComplete="one-time-code"
                  placeholder="000000"
                />
              </div>
              <Button type="submit" variant="destructive" disabled={busy}>
                {busy ? 'Disabling' : 'Disable MFA'}
              </Button>
            </form>
            <MfaRecovery />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
