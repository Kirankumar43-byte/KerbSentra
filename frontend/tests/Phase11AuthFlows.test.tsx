import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { MfaChallenge } from '@/features/auth/MfaChallenge';
import { MfaEnrollment } from '@/features/auth/MfaEnrollment';
import { MfaRecovery } from '@/features/auth/MfaRecovery';
import { ApiError } from '@/services/api';

const fixtures = vi.hoisted(() => ({
  challenge: {
    mfa_required: true as const,
    challenge_token: 'challenge-token',
    expires_at: '2026-11-26T12:00:00Z',
    allowed_methods: ['totp', 'recovery_code'] as Array<'totp' | 'recovery_code'>,
  },
  enrollment: {
    method: 'totp' as const,
    secret: 'JBSWY3DPEHPK3PXP',
    uri: 'otpauth://totp/KERBSENTRA:analyst?secret=JBSWY3DPEHPK3PXP',
    recovery_codes: ['recovery-one', 'recovery-two'],
    status: 'pending' as const,
  },
}));

const mocks = vi.hoisted(() => ({
  completeMfaChallenge: vi.fn(),
  mfaStatus: vi.fn(),
  enroll: vi.fn(),
  activate: vi.fn(),
  regenerateRecoveryCodes: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: null,
    tokens: { accessToken: 'memory', csrfToken: 'csrf' },
    denial: null,
    mfaChallenge: fixtures.challenge,
    login: vi.fn(),
    completeMfaChallenge: mocks.completeMfaChallenge,
    cancelMfaChallenge: vi.fn(),
    mfa: {
      status: mocks.mfaStatus,
      enroll: mocks.enroll,
      activate: mocks.activate,
      disable: vi.fn(),
      regenerateRecoveryCodes: mocks.regenerateRecoveryCodes,
      resetUser: vi.fn(),
    },
    clearDenial: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

const { challenge, enrollment } = fixtures;

function renderWithQueryClient(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

describe('Phase 11 MFA flows', () => {
  beforeEach(() => {
    mocks.completeMfaChallenge.mockReset();
    mocks.mfaStatus.mockReset();
    mocks.enroll.mockReset();
    mocks.activate.mockReset();
    mocks.regenerateRecoveryCodes.mockReset();
    mocks.completeMfaChallenge.mockResolvedValue(undefined);
    mocks.mfaStatus.mockResolvedValue({
      enabled: false,
      required: false,
      pending: false,
      recovery_codes_remaining: 0,
    });
    mocks.enroll.mockResolvedValue(enrollment);
    mocks.activate.mockResolvedValue({ status: 'enabled' });
    mocks.regenerateRecoveryCodes.mockResolvedValue({ recovery_codes: ['new-recovery-code'] });
  });

  it('submits a TOTP factor without reusing the challenge token as an access token', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(
      <MfaChallenge challenge={challenge} onCancel={vi.fn()} onSuccess={vi.fn()} />,
    );

    await user.type(screen.getByLabelText('Authenticator code'), '123456');
    await user.click(screen.getByRole('button', { name: 'Verify and sign in' }));

    await waitFor(() =>
      expect(mocks.completeMfaChallenge).toHaveBeenCalledWith({
        challenge_token: 'challenge-token',
        code: '123456',
      }),
    );
  });

  it('submits exactly one recovery factor for a recovery challenge', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(
      <MfaChallenge
        challenge={{ ...challenge, allowed_methods: ['recovery_code'] }}
        onCancel={vi.fn()}
        onSuccess={vi.fn()}
      />,
    );

    await user.type(screen.getByLabelText('Recovery code'), 'recovery-one');
    await user.click(screen.getByRole('button', { name: 'Verify and sign in' }));

    await waitFor(() =>
      expect(mocks.completeMfaChallenge).toHaveBeenCalledWith({
        challenge_token: 'challenge-token',
        recovery_code: 'recovery-one',
      }),
    );
  });

  it('shows a safe message for an invalid MFA code', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(
      <MfaChallenge challenge={challenge} onCancel={vi.fn()} onSuccess={vi.fn()} />,
    );
    mocks.completeMfaChallenge.mockRejectedValue(
      new ApiError(400, 'auth.mfa_invalid_code', 'invalid code supplied'),
    );

    await user.type(screen.getByLabelText('Authenticator code'), '000000');
    await user.click(screen.getByRole('button', { name: 'Verify and sign in' }));

    expect(await screen.findByTestId('mfa-challenge-error')).toHaveTextContent(
      'The verification code was not accepted.',
    );
    expect(screen.getByTestId('mfa-challenge-error')).not.toHaveTextContent(
      'invalid code supplied',
    );
  });

  it('surfaces a rate-limit retry interval without exposing raw error detail', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(
      <MfaChallenge challenge={challenge} onCancel={vi.fn()} onSuccess={vi.fn()} />,
    );
    mocks.completeMfaChallenge.mockRejectedValue(
      new ApiError(
        429,
        'auth.mfa_rate_limited',
        'internal limiter detail',
        undefined,
        undefined,
        30,
      ),
    );

    await user.type(screen.getByLabelText('Authenticator code'), '123456');
    await user.click(screen.getByRole('button', { name: 'Verify and sign in' }));

    expect(await screen.findByTestId('mfa-challenge-error')).toHaveTextContent(
      'Too many requests. Try again in 30 seconds.',
    );
    expect(screen.getByTestId('mfa-challenge-error')).not.toHaveTextContent(
      'internal limiter detail',
    );
  });

  it('starts enrollment and displays one-time secret and recovery codes', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(<MfaEnrollment />);

    expect(await screen.findByText('Not enabled')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Set up multi-factor authentication' }));

    expect(await screen.findByTestId('mfa-secret')).toHaveTextContent('JBSWY3DPEHPK3PXP');
    expect(screen.getByTestId('recovery-codes')).toHaveTextContent('recovery-one');
    expect(screen.getByText('Store these codes now')).toBeInTheDocument();
  });

  it('regenerates recovery codes after an authenticator confirmation', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(<MfaRecovery />);

    await user.type(screen.getByLabelText('Authenticator code'), '123456');
    await user.click(screen.getByRole('button', { name: 'Regenerate recovery codes' }));

    await waitFor(() => expect(mocks.regenerateRecoveryCodes).toHaveBeenCalledWith('123456'));
    expect(await screen.findByTestId('recovery-codes')).toHaveTextContent('new-recovery-code');
  });
});
