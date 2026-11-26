import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AlertsPage } from '@/features/detections/AlertsPage';

const mocks = vi.hoisted(() => ({
  alertsMock: vi.fn(),
  alertDetailMock: vi.fn(),
  updateMock: vi.fn(),
  feedbackMock: vi.fn(),
  noteMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['alerts.read', 'alerts.feedback'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    alerts: mocks.alertsMock,
    alertDetail: mocks.alertDetailMock,
    updateAlert: mocks.updateMock,
    alertFeedback: mocks.feedbackMock,
    alertNote: mocks.noteMock,
  },
}));

const evidenceEvent = {
  id: 'event-1',
  occurred_at: '2026-11-25T10:00:00Z',
  provider: 'wazuh',
  event_code: '4625',
  action: 'logon_failure',
  outcome: 'failure',
  identity_name: 'svc_backup',
  target_identity_name: null,
  asset_name: 'DC01',
  source_ip: '192.0.2.10',
  attributes: {},
};

const alert = {
  id: 'alert-1',
  rule_id: 'rule-1',
  detection_version_id: 'version-1',
  dedupe_key: 'dedupe-1',
  group_key: null,
  severity: 'high',
  status: 'new',
  assigned_to: null,
  title: 'Failed logon burst',
  description: 'Repeated failed logon events.',
  identity_name: 'svc_backup',
  target_identity_name: null,
  asset_name: 'DC01',
  source_ip: '192.0.2.10',
  occurred_at: '2026-11-25T10:00:00Z',
  detected_at: '2026-11-25T10:01:00Z',
  created_at: '2026-11-25T10:01:00Z',
  updated_at: '2026-11-25T10:01:00Z',
  mitre_techniques: [{ id: 'T1110', name: 'Brute Force' }],
  detail: {},
  rule_key: 'KS-WIN-010',
  rule_version: '1.0.0',
  evidence: [
    {
      id: 'evidence-1',
      normalized_event_id: 'event-1',
      role: 'match',
      summary: {},
      event: evidenceEvent,
    },
  ],
  notes: [],
  feedback: [],
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AlertsPage />
    </QueryClientProvider>,
  );
}

describe('AlertsPage', () => {
  afterEach(() => {
    for (const mock of Object.values(mocks)) {
      mock.mockReset();
    }
  });

  it('renders the alert queue with filters', async () => {
    mocks.alertsMock.mockResolvedValue({ items: [alert], next_cursor: null });

    renderPage();

    await waitFor(() => expect(mocks.alertsMock).toHaveBeenCalled());
    expect(await screen.findByText('KS-WIN-010')).toBeInTheDocument();
    expect(screen.getByText('svc_backup')).toBeInTheDocument();
    expect(screen.getByText('DC01')).toBeInTheDocument();
    expect(screen.getByLabelText('Severity')).toBeInTheDocument();
    expect(screen.getByLabelText('Status')).toBeInTheDocument();
  });

  it('shows evidence and records analyst actions', async () => {
    const user = userEvent.setup();
    mocks.alertsMock.mockResolvedValue({ items: [alert], next_cursor: null });
    mocks.alertDetailMock.mockResolvedValue(alert);
    mocks.updateMock.mockResolvedValue(alert);
    mocks.feedbackMock.mockResolvedValue(alert);
    mocks.noteMock.mockResolvedValue(alert);

    renderPage();
    await screen.findByText('KS-WIN-010');
    await user.click(screen.getByRole('button', { name: 'Inspect' }));

    expect(await screen.findByRole('heading', { name: 'Evidence' })).toBeInTheDocument();
    expect(screen.getByText('4625')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Assigned to'), 'analyst-1');
    await user.click(screen.getByRole('button', { name: 'Update alert' }));
    await waitFor(() => expect(mocks.updateMock).toHaveBeenCalled());

    await user.click(screen.getByRole('button', { name: 'Record feedback' }));
    await waitFor(() => expect(mocks.feedbackMock).toHaveBeenCalled());

    await user.type(screen.getByLabelText('Investigation note'), 'Confirmed in synthetic fixture.');
    await user.click(screen.getByRole('button', { name: 'Add note' }));
    await waitFor(() => expect(mocks.noteMock).toHaveBeenCalled());
  });
});
