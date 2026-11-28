import { describe, expect, it } from 'vitest';

import { formatApiError } from '@/lib/apiErrors';
import { ApiError } from '@/services/api';

describe('formatApiError', () => {
  it('maps backend credential errors to a safe message', () => {
    expect(
      formatApiError(new ApiError(401, 'auth.invalid_credentials', 'internal credential detail')),
    ).toBe('Email or password was not accepted.');
  });

  it('maps login rate-limit errors with the retry interval', () => {
    expect(
      formatApiError(
        new ApiError(429, 'auth.rate_limited', 'internal limiter detail', undefined, undefined, 45),
      ),
    ).toBe('Too many requests. Try again in 45 seconds.');
  });

  it('maps unavailable security controls without exposing backend detail', () => {
    const message = formatApiError(
      new ApiError(
        503,
        'security.control_unavailable',
        'rate limiting is unavailable',
        undefined,
        undefined,
        900,
      ),
    );

    expect(message).toBe(
      'Security verification is temporarily unavailable. Try again in 900 seconds.',
    );
    expect(message).not.toContain('rate limiting is unavailable');
  });

  it('returns a generic message for unmapped codes and non-API errors', () => {
    expect(formatApiError(new ApiError(500, 'unexpected.code', 'secret stack detail'))).toBe(
      'The request could not be completed.',
    );
    expect(formatApiError(new Error('secret stack detail'))).toBe(
      'The request could not be completed.',
    );
  });
});
