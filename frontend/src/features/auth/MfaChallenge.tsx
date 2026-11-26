import { useState, type FormEvent } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useAuth } from '@/hooks/useAuth';
import { formatApiError } from '@/lib/apiErrors';
import type { MfaChallengeResponse, MfaMethod } from '@/types/api';

interface MfaChallengeProps {
  challenge: MfaChallengeResponse;
  onCancel: () => void;
  onSuccess: () => void;
}

export function MfaChallenge({ challenge, onCancel, onSuccess }: MfaChallengeProps) {
  const auth = useAuth();
  const supportsRecovery = challenge.allowed_methods.some(
    (allowed) => allowed === 'recovery_code' || allowed === 'recovery',
  );
  const defaultMethod: MfaMethod = challenge.allowed_methods.includes('totp')
    ? 'totp'
    : 'recovery_code';
  const [method, setMethod] = useState<MfaMethod>(defaultMethod);
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!code.trim()) {
      setError(
        method === 'totp'
          ? 'Enter the six-digit code from your authenticator.'
          : 'Enter a recovery code.',
      );
      return;
    }
    setIsSubmitting(true);
    try {
      await auth.completeMfaChallenge(
        method === 'totp'
          ? { challenge_token: challenge.challenge_token, code: code.trim() }
          : { challenge_token: challenge.challenge_token, recovery_code: code.trim() },
      );
      setCode('');
      onSuccess();
    } catch (submitError) {
      setError(formatApiError(submitError));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={(event) => void submit(event)} className="space-y-4" noValidate>
      <div className="rounded-lg border border-ink-700 bg-ink-950/60 p-3 text-xs text-slate-400">
        Multi-factor verification is required. This challenge expires at{' '}
        <span className="text-slate-200">{challenge.expires_at}</span>.
      </div>
      {error ? (
        <Alert
          data-testid="mfa-challenge-error"
          className="border-red-500/40 bg-red-500/10 text-red-200"
        >
          {error}
        </Alert>
      ) : null}
      <div className="space-y-2">
        <Label htmlFor="mfa-method">Verification method</Label>
        <select
          id="mfa-method"
          className="flex h-9 w-full rounded-md border border-ink-700 bg-ink-950 px-3 text-sm text-slate-100"
          value={method}
          onChange={(event) => {
            setMethod(event.target.value as MfaMethod);
            setCode('');
            setError(null);
          }}
        >
          {challenge.allowed_methods.includes('totp') ? (
            <option value="totp">Authenticator code</option>
          ) : null}
          {supportsRecovery ? <option value="recovery_code">Recovery code</option> : null}
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="mfa-code">
          {method === 'totp' ? 'Authenticator code' : 'Recovery code'}
        </Label>
        <Input
          id="mfa-code"
          value={code}
          onChange={(event) => setCode(event.target.value)}
          autoComplete="one-time-code"
          placeholder={method === 'totp' ? '000000' : 'recovery code'}
        />
      </div>
      <div className="flex gap-2">
        <Button type="submit" className="flex-1" disabled={isSubmitting}>
          {isSubmitting ? 'Verifying' : 'Verify and sign in'}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
