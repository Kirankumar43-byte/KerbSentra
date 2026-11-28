import { ApiError } from '@/services/api';

const errorMessages: Record<string, string> = {
  invalid_credentials: 'Email or password was not accepted.',
  'auth.invalid_credentials': 'Email or password was not accepted.',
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

const rateLimitCodes = new Set([
  'ratelimit.exceeded',
  'auth.rate_limited',
  'auth.mfa_rate_limited',
]);

const unavailableMessages: Record<string, string> = {
  'security.control_unavailable': 'Security verification is temporarily unavailable.',
  service_unavailable: 'The service is temporarily unavailable.',
};

function withRetry(message: string, retryAfterSeconds: number | null): string {
  if (retryAfterSeconds === null) {
    return `${message} Try again shortly.`;
  }
  const unit = retryAfterSeconds === 1 ? 'second' : 'seconds';
  return `${message} Try again in ${retryAfterSeconds} ${unit}.`;
}

export function formatApiError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return 'The request could not be completed.';
  }
  if (rateLimitCodes.has(error.code)) {
    return withRetry('Too many requests.', error.retryAfterSeconds);
  }
  if (error.code in unavailableMessages) {
    return withRetry(unavailableMessages[error.code], error.retryAfterSeconds);
  }
  return errorMessages[error.code] ?? 'The request could not be completed.';
}
