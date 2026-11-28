import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { LoginForm } from '@/features/auth/LoginForm';
import { ApiError } from '@/services/api';

const { loginMock } = vi.hoisted(() => ({ loginMock: vi.fn() }));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'unauthenticated',
    user: null,
    tokens: { accessToken: null, csrfToken: null },
    login: loginMock,
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

function renderForm() {
  return render(
    <MemoryRouter>
      <LoginForm />
    </MemoryRouter>,
  );
}

describe('LoginForm', () => {
  beforeEach(() => {
    loginMock.mockReset();
  });

  it('labels controls for assistive technology and validates empty input', async () => {
    const user = userEvent.setup();
    renderForm();

    expect(screen.getByRole('textbox', { name: 'Email' })).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');

    await user.click(screen.getByRole('button', { name: /^Sign in$/ }));

    expect(await screen.findByText('Email is required')).toBeInTheDocument();
    expect(screen.getByText('Password is required')).toBeInTheDocument();
    expect(loginMock).not.toHaveBeenCalled();
  });

  it('shows a safe error when credentials are rejected', async () => {
    const user = userEvent.setup();
    loginMock.mockRejectedValue(
      new ApiError(401, 'invalid_credentials', 'Invalid email or password'),
    );
    renderForm();

    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'analyst@lab.local');
    await user.type(screen.getByLabelText('Password'), 'wrong-password');
    await user.click(screen.getByRole('button', { name: /^Sign in$/ }));

    expect(await screen.findByTestId('login-error')).toHaveTextContent(
      'Email or password was not accepted.',
    );
    expect(screen.getByTestId('login-error')).not.toHaveTextContent('token');
  });

  it('submits valid credentials to the auth API', async () => {
    const user = userEvent.setup();
    loginMock.mockResolvedValue(undefined);
    renderForm();

    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'analyst@lab.local');
    await user.type(screen.getByLabelText('Password'), 'correct-password');
    await user.click(screen.getByRole('button', { name: /^Sign in$/ }));

    await waitFor(() => {
      expect(loginMock).toHaveBeenCalledWith('analyst@lab.local', 'correct-password');
    });
  });

  it('shows a safe unavailable-security error without backend details', async () => {
    const user = userEvent.setup();
    loginMock.mockRejectedValue(
      new ApiError(
        503,
        'security.control_unavailable',
        'rate limiting is unavailable',
        undefined,
        undefined,
        900,
      ),
    );
    renderForm();

    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'analyst@lab.local');
    await user.type(screen.getByLabelText('Password'), 'wrong-password');
    await user.click(screen.getByRole('button', { name: /^Sign in$/ }));

    const error = await screen.findByTestId('login-error');
    expect(error).toHaveTextContent(
      'Security verification is temporarily unavailable. Try again in 900 seconds.',
    );
    expect(error).not.toHaveTextContent('rate limiting is unavailable');
  });

  it('shows a loading state and prevents duplicate submissions', async () => {
    const user = userEvent.setup();
    let release: (() => void) | undefined;
    loginMock.mockImplementation(
      () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    );
    renderForm();

    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'analyst@lab.local');
    await user.type(screen.getByLabelText('Password'), 'correct-password');
    const form = screen.getByRole('textbox', { name: 'Email' }).closest('form');
    expect(form).not.toBeNull();

    fireEvent.submit(form!);
    await waitFor(() => expect(loginMock).toHaveBeenCalledTimes(1));

    expect(await screen.findByRole('button', { name: 'Signing in…' })).toBeDisabled();
    fireEvent.submit(form!);
    expect(loginMock).toHaveBeenCalledTimes(1);

    release?.();
  });
});
