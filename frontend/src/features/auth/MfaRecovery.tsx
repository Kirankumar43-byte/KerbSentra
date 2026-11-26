import { useState, type FormEvent } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useAuth } from '@/hooks/useAuth';
import { formatApiError } from '@/lib/apiErrors';

interface MfaRecoveryProps {
  recoveryCodes?: string[];
}

export function MfaRecovery({ recoveryCodes = [] }: MfaRecoveryProps) {
  const auth = useAuth();
  const [generatedCodes, setGeneratedCodes] = useState<string[]>([]);
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const codes = generatedCodes.length > 0 ? generatedCodes : recoveryCodes;

  const regenerate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!code.trim()) {
      setError('Enter an authenticator code to regenerate recovery codes.');
      return;
    }
    setIsSubmitting(true);
    try {
      const result = await auth.mfa.regenerateRecoveryCodes(code.trim());
      setGeneratedCodes(result.recovery_codes);
      setCode('');
    } catch (regenerateError) {
      setError(formatApiError(regenerateError));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Recovery codes</CardTitle>
        <CardDescription>
          Single-use codes are shown once. Regeneration invalidates the previous set.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {codes.length > 0 ? (
          <div
            className="rounded-lg border border-ink-700 bg-ink-950/60 p-3"
            data-testid="recovery-codes"
          >
            <p className="pb-2 text-xs font-semibold tracking-wide text-slate-400 uppercase">
              Store these codes now
            </p>
            <ul className="grid gap-1 font-mono text-xs text-slate-200 sm:grid-cols-2">
              {codes.map((recoveryCode) => (
                <li key={recoveryCode}>{recoveryCode}</li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-sm text-slate-500">No recovery codes are displayed.</p>
        )}
        {error ? (
          <Alert
            data-testid="mfa-recovery-error"
            className="border-red-500/40 bg-red-500/10 text-red-200"
          >
            {error}
          </Alert>
        ) : null}
        <form onSubmit={(event) => void regenerate(event)} className="space-y-3" noValidate>
          <div className="space-y-2">
            <Label htmlFor="recovery-confirmation">Authenticator code</Label>
            <Input
              id="recovery-confirmation"
              value={code}
              onChange={(event) => setCode(event.target.value)}
              autoComplete="one-time-code"
              placeholder="000000"
            />
          </div>
          <Button type="submit" variant="outline" disabled={isSubmitting}>
            {isSubmitting ? 'Regenerating' : 'Regenerate recovery codes'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
