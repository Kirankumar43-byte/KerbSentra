import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { RequirePermission } from '@/features/auth/RequirePermission';

const { useAuthMock } = vi.hoisted(() => ({ useAuthMock: vi.fn() }));

vi.mock('@/hooks/useAuth', () => ({ useAuth: useAuthMock }));

function renderProtectedRoute() {
  return render(
    <MemoryRouter initialEntries={['/protected']}>
      <Routes>
        <Route element={<RequirePermission permissions={['rules.read']} />}>
          <Route path="/protected" element={<p>Protected content</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('RequirePermission', () => {
  beforeEach(() => {
    useAuthMock.mockReset();
    useAuthMock.mockReturnValue({
      status: 'authenticated',
      user: { permissions: ['rules.read'] },
      tokens: { accessToken: 'memory', csrfToken: 'csrf' },
      denial: null,
      mfaChallenge: null,
    });
  });

  it('renders the route when the operator holds the permission', () => {
    renderProtectedRoute();
    expect(screen.getByText('Protected content')).toBeInTheDocument();
    expect(screen.queryByTestId('access-denied')).not.toBeInTheDocument();
  });

  it('renders a stable denied state when the permission is missing', () => {
    useAuthMock.mockReturnValue({
      status: 'authenticated',
      user: { permissions: [] },
      tokens: { accessToken: 'memory', csrfToken: 'csrf' },
      denial: null,
      mfaChallenge: null,
    });
    renderProtectedRoute();

    expect(screen.getByTestId('access-denied')).toBeInTheDocument();
    expect(screen.getByText('authz.function_denied')).toBeInTheDocument();
    expect(screen.queryByText('Protected content')).not.toBeInTheDocument();
  });

  it('preserves a function denial raised by the API', () => {
    useAuthMock.mockReturnValue({
      status: 'authenticated',
      user: { permissions: ['rules.read'] },
      tokens: { accessToken: 'memory', csrfToken: 'csrf' },
      denial: {
        code: 'authz.object_denied',
        message: 'That incident is outside your scope.',
        path: '/api/v1/incidents/incident-1',
      },
      mfaChallenge: null,
    });
    renderProtectedRoute();

    expect(screen.getByTestId('access-denied')).toHaveTextContent(
      'That incident is outside your scope.',
    );
    expect(screen.getByText('authz.object_denied')).toBeInTheDocument();
  });
});
