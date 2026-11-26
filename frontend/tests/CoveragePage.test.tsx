import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CoveragePage } from '@/features/detections/CoveragePage';

const mocks = vi.hoisted(() => ({
  coverageMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['rules.read'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: { coverage: mocks.coverageMock },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <CoveragePage />
    </QueryClientProvider>,
  );
}

describe('CoveragePage', () => {
  afterEach(() => {
    mocks.coverageMock.mockReset();
  });

  it('renders catalog coverage, techniques, and limitations', async () => {
    mocks.coverageMock.mockResolvedValue({
      rules: 8,
      active_rules: 6,
      enabled_versions: 6,
      rule_tests: 31,
      mapped_rules: 5,
      unmapped_rules: 1,
      by_severity: { high: 4, medium: 2 },
      techniques: [{ id: 'T1110', name: 'Brute Force' }],
      limitations: ['Coverage is limited to synthetic fixtures.'],
    });

    renderPage();

    expect(await screen.findByText('31')).toBeInTheDocument();
    expect(screen.getByText('Detection coverage')).toBeInTheDocument();
    expect(screen.getByText('T1110')).toBeInTheDocument();
    expect(screen.getByText('Coverage is limited to synthetic fixtures.')).toBeInTheDocument();
  });
});
