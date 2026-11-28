import { zodResolver } from '@hookform/resolvers/zod';
import { Eye, EyeOff, LoaderCircle, ShieldAlert } from 'lucide-react';
import { useRef, useState, type FormEvent } from 'react';
import { useForm } from 'react-hook-form';
import { useLocation, useNavigate } from 'react-router-dom';
import { z } from 'zod';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { MfaChallenge } from '@/features/auth/MfaChallenge';
import { useAuth } from '@/hooks/useAuth';
import { formatApiError } from '@/lib/apiErrors';
import { isMfaChallengeResult, type MfaChallengeResponse } from '@/types/api';

const googleClientId =
  typeof import.meta.env.VITE_GOOGLE_CLIENT_ID === 'string'
    ? import.meta.env.VITE_GOOGLE_CLIENT_ID.trim()
    : '';

const loginSchema = z.object({
  email: z.string().min(1, 'Email is required').email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginForm() {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [formError, setFormError] = useState<string | null>(null);
  const [googleMessage, setGoogleMessage] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [challenge, setChallenge] = useState<MfaChallengeResponse | null>(null);
  const submittingRef = useRef(false);
  const form = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });
  const { errors, isSubmitting } = form.formState;
  const isBusy = isSubmitting || auth.status === 'loading';

  const redirectTo = () => {
    const destination = (location.state as { from?: string } | null)?.from ?? '/dashboard';
    void navigate(destination, { replace: true });
  };

  const handleValidSubmit = async (values: LoginFormValues) => {
    if (submittingRef.current) {
      return;
    }
    submittingRef.current = true;
    setFormError(null);
    setGoogleMessage(null);
    try {
      const result = await auth.login(values.email, values.password);
      if (result && isMfaChallengeResult(result)) {
        setChallenge(result);
        return;
      }
      redirectTo();
    } catch (error) {
      setFormError(formatApiError(error));
    } finally {
      submittingRef.current = false;
    }
  };

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    void form.handleSubmit(handleValidSubmit)(event);
  };

  const handleGoogleSignIn = () => {
    if (!googleClientId) {
      setGoogleMessage(
        'Google sign-in is not configured. Set VITE_GOOGLE_CLIENT_ID and complete the documented OAuth setup before enabling it.',
      );
      return;
    }
    setGoogleMessage(
      'Google sign-in configuration was detected, but this environment has no verified backend OAuth callback. Complete the documented backend integration before using it.',
    );
  };

  if (challenge) {
    return (
      <div className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">Multi-factor verification</h2>
          <p className="pt-1 text-sm text-slate-400">
            Confirm your second factor to complete sign-in.
          </p>
        </div>
        <MfaChallenge
          challenge={challenge}
          onCancel={() => {
            auth.cancelMfaChallenge();
            setChallenge(null);
          }}
          onSuccess={() => {
            setChallenge(null);
            redirectTo();
          }}
        />
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5" aria-busy={isBusy} noValidate>
      {formError ? (
        <Alert
          data-testid="login-error"
          aria-live="assertive"
          className="border-red-500/40 bg-red-500/10 text-red-200"
        >
          {formError}
        </Alert>
      ) : null}
      {googleMessage ? (
        <Alert className="border-amber-500/35 bg-amber-500/10 text-amber-100">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>{googleMessage}</p>
          </div>
        </Alert>
      ) : null}

      <div className="space-y-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          type="email"
          autoComplete="username"
          placeholder="analyst@lab.local"
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? 'email-error' : undefined}
          {...form.register('email')}
        />
        {errors.email ? (
          <p id="email-error" className="text-xs text-red-300">
            {errors.email.message}
          </p>
        ) : null}
      </div>

      <div className="space-y-2">
        <Label htmlFor="password">Password</Label>
        <div className="relative">
          <Input
            id="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            className="pr-11"
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? 'password-error' : undefined}
            {...form.register('password')}
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="absolute top-0 right-0 h-10 w-10"
            aria-label={showPassword ? 'Hide password' : 'Show password'}
            onClick={() => setShowPassword((visible) => !visible)}
          >
            {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </Button>
        </div>
        {errors.password ? (
          <p id="password-error" className="text-xs text-red-300">
            {errors.password.message}
          </p>
        ) : null}
      </div>

      <Button type="submit" className="w-full" disabled={isBusy}>
        {isBusy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : null}
        {isBusy ? 'Signing in…' : 'Sign in'}
      </Button>

      <div className="relative py-1">
        <div className="absolute inset-0 flex items-center">
          <span className="w-full border-t border-ink-700/70" />
        </div>
        <div className="relative flex justify-center text-[11px] uppercase tracking-[0.16em]">
          <span className="bg-panel px-2 text-slate-500">or</span>
        </div>
      </div>

      <Button
        type="button"
        variant="outline"
        className="w-full"
        onClick={handleGoogleSignIn}
        aria-describedby="google-auth-status"
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
          <path
            fill="#EA4335"
            d="M12 10.2v3.9h5.4c-.2 1.2-.9 2.2-2 2.9l3.2 2.5c1.9-1.7 3-4.3 3-7.3 0-.7-.1-1.4-.2-2H12z"
          />
          <path
            fill="#34A853"
            d="M12 22c2.7 0 5-0.9 6.6-2.5l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.8-1.8-5.6-4.2H3.1v2.6C4.7 19.7 8.1 22 12 22z"
          />
          <path
            fill="#4A90E2"
            d="M6.4 13.8c-.2-.6-.3-1.2-.3-1.8s.1-1.2.3-1.8V7.6H3.1C2.4 9 2 10.5 2 12s.4 3 1.1 4.4l3.3-2.6z"
          />
          <path
            fill="#FBBC05"
            d="M12 5.9c1.5 0 2.8.5 3.9 1.5l2.9-2.9C17 2.9 14.7 2 12 2 8.1 2 4.7 4.3 3.1 7.6l3.3 2.6c.8-2.4 3-4.3 5.6-4.3z"
          />
        </svg>
        Sign in with Google
      </Button>
      <p id="google-auth-status" className="text-[11px] leading-relaxed text-slate-500">
        {googleClientId
          ? 'Google OAuth configuration detected. Backend OAuth callback verification is still required before production use.'
          : 'Google sign-in requires configuration. Existing email/password authentication remains available.'}
      </p>
    </form>
  );
}
