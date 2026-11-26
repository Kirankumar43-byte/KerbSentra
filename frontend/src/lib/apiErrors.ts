import { ApiError } from '@/services/api';

const errorMessages: Record<string, string> = {
  invalid_credentials: 'Email or password was not accepted.',
  'auth.mfa_invalid_code': 'The verification code was not accepted.',
  'auth.mfa_recovery_invalid': 'The recovery code was not accepted.',
  'auth.mfa_challenge_expired': 'The verification challenge expired. Sign in again.',
  'auth.mfa_required': 'Multi-factor verification is required.',
  'auth.mfa_unavailable': 'Multi-factor authentication is unavailable.',
  'auth.mfa_enroll_denied': 'Enrollment could not be started.',
  'auth.mfa_disable_denied': 'Multi-factor authentication could not be disabled.',
  'auth.mfa_reset_denied': 'The MFA reset was denied.',
  'authz.function_denied': 'You do not have permission to perform this action.',
  'authz.object_denied': 'You do not have access to this resource.',
};

export function formatApiError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return 'The request could not be completed.';
  }
  if (error.code === 'ratelimit.exceeded' || error.code === 'auth.mfa_rate_limited') {
    if (error.retryAfterSeconds !== null) {
      const unit = error.retryAfterSeconds === 1 ? 'second' : 'seconds';
      return `Too many requests. Try again in ${error.retryAfterSeconds} ${unit}.`;
    }
    return 'Too many requests. Wait before trying again.';
  }
  return errorMessages[error.code] ?? error.message ?? 'The request could not be completed.';
}
