import { zodResolver } from '@hookform/resolvers/zod';
import { Eye, EyeOff, LoaderCircle } from 'lucide-react';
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
        <div className="flex items-center justify-between">
          <Label htmlFor="password">Password</Label>
        </div>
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
    </form>
  );
}
