import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import type * as ReactRouterDom from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { IncidentDetailPage } from '@/features/incidents/IncidentDetailPage';
import { IncidentsPage } from '@/features/incidents/IncidentsPage';

const mocks = vi.hoisted(() => ({
  navigateMock: vi.fn(),
  incidentsMock: vi.fn(),
  createIncidentMock: vi.fn(),
  incidentDetailMock: vi.fn(),
  timelineMock: vi.fn(),
  reportMock: vi.fn(),
  notesMock: vi.fn(),
  eventsMock: vi.fn(),
  evidenceMock: vi.fn(),
  playbooksMock: vi.fn(),
  responseRequestsMock: vi.fn(),
  verifyMock: vi.fn(),
  decisionMock: vi.fn(),
  executeMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: {
      permissions: [
        'incidents.read',
        'incidents.write',
        'evidence.read',
        'evidence.write',
        'response.read',
        'response.request',
        'response.approve',
        'response.execute',
      ],
    },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    incidents: mocks.incidentsMock,
    createIncident: mocks.createIncidentMock,
    incidentDetail: mocks.incidentDetailMock,
    incidentTimeline: mocks.timelineMock,
    incidentReport: mocks.reportMock,
    incidentNotes: mocks.notesMock,
    incidentEvents: mocks.eventsMock,
    incidentEvidence: mocks.evidenceMock,
    playbooks: mocks.playbooksMock,
    responseRequests: mocks.responseRequestsMock,
    transitionIncident: vi.fn(),
    addIncidentNote: vi.fn(),
    addIncidentEvent: vi.fn(),
    collectEventEvidence: vi.fn(),
    uploadEvidence: vi.fn(),
    verifyEvidence: mocks.verifyMock,
    evidenceCustody: vi.fn(),
    evidenceDownload: vi.fn(),
    createResponseRequest: vi.fn(),
    decideResponseRequest: mocks.decisionMock,
    executeResponse: mocks.executeMock,
  },
}));

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof ReactRouterDom>();
  return {
    ...actual,
    useNavigate: () => mocks.navigateMock,
    useParams: () => ({ incidentId: 'incident-1' }),
  };
});

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const incident = {
  id: 'incident-1',
  title: 'Suspicious privileged logon',
  severity: 'high',
  status: 'new',
  assigned_to: null,
  opened_by: null,
  closed_at: null,
  closure_summary: null,
  created_at: '2026-11-26T10:00:00Z',
  updated_at: '2026-11-26T10:00:00Z',
  alert_ids: ['alert-1'],
  normalized_event_ids: ['event-1'],
  evidence_count: 1,
};

const note = {
  id: 'note-1',
  incident_id: 'incident-1',
  author_user_id: null,
  body: 'Confirmed in synthetic fixture.',
  created_at: '2026-11-26T10:02:00Z',
};

const linkedEvent = {
  id: 'link-1',
  incident_id: 'incident-1',
  alert_id: 'alert-1',
  normalized_event_id: null,
  relation: 'trigger',
  added_by: null,
  created_at: '2026-11-26T10:01:00Z',
};

const evidence = {
  id: 'evidence-1',
  incident_id: 'incident-1',
  normalized_event_id: 'event-1',
  sha256: 'b'.repeat(64),
  source_type: 'event',
  source_identifier: 'event-1',
  collected_at: '2026-11-26T10:03:00Z',
  collected_by: null,
  mime_type: 'application/json',
  byte_size: 128,
  original_filename: null,
  data_class: 'synthetic_fixture',
};

const playbook = {
  id: 'playbook-1',
  key: 'SIM-LOCK-ACCOUNT',
  title: 'Simulate account lock',
  description: 'Simulates an account lock without changing directory state.',
  mode: 'simulation',
  action_type: 'lock_account',
  enabled: true,
  created_at: '2026-11-26T09:00:00Z',
  updated_at: '2026-11-26T09:00:00Z',
};

const pendingRequest = {
  id: 'approval-1',
  incident_id: 'incident-1',
  playbook_id: 'playbook-1',
  requested_by: null,
  approved_by: null,
  target_type: 'identity',
  target_identifier: 'svc_backup',
  environment_name: 'local-simulation',
  status: 'pending',
  reason: 'Simulate containment.',
  decided_at: null,
  expires_at: '2026-11-26T10:20:00Z',
  consumed_at: null,
  created_at: '2026-11-26T10:10:00Z',
  limitations: [],
};

const approvedRequest = {
  ...pendingRequest,
  id: 'approval-2',
  status: 'approved',
  approved_by: 'admin-1',
};

const timeline = {
  incident_id: 'incident-1',
  items: [
    {
      id: 'timeline-1',
      kind: 'incident',
      at: '2026-11-26T10:00:00Z',
      summary: 'Incident opened',
      details: {},
    },
  ],
  limitations: [],
};

function mockDetailData() {
  mocks.incidentDetailMock.mockResolvedValue(incident);
  mocks.timelineMock.mockResolvedValue(timeline);
  mocks.reportMock.mockResolvedValue({
    incident,
    timeline,
    evidence_ids: ['evidence-1'],
    limitations: [],
  });
  mocks.notesMock.mockResolvedValue([note]);
  mocks.eventsMock.mockResolvedValue([linkedEvent]);
  mocks.evidenceMock.mockResolvedValue({ items: [evidence], limitations: [] });
  mocks.playbooksMock.mockResolvedValue({ items: [playbook], limitations: [] });
  mocks.responseRequestsMock.mockResolvedValue({
    items: [pendingRequest, approvedRequest],
    next_cursor: null,
    limitations: [],
  });
}

describe('Phase 9 incident screens', () => {
  afterEach(() => {
    for (const mock of Object.values(mocks)) {
      mock.mockReset();
    }
  });

  it('lists incidents and opens the selected incident', async () => {
    const user = userEvent.setup();
    mocks.incidentsMock.mockResolvedValue({
      items: [incident],
      next_cursor: null,
      limitations: [],
    });
    mocks.createIncidentMock.mockResolvedValue(incident);

    renderPage(<IncidentsPage />);

    expect(await screen.findByText('Suspicious privileged logon')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Title'), 'Suspicious privileged logon');
    await user.type(screen.getByLabelText('Source ID'), 'alert-1');
    await user.click(screen.getByRole('button', { name: 'Create incident' }));

    await waitFor(() => expect(mocks.createIncidentMock).toHaveBeenCalled());
    await waitFor(() => expect(mocks.navigateMock).toHaveBeenCalledWith('/incidents/incident-1'));
  });

  it('shows evidence and response workflow actions', async () => {
    const user = userEvent.setup();
    mockDetailData();
    mocks.verifyMock.mockResolvedValue({
      evidence_id: 'evidence-1',
      expected_sha256: evidence.sha256,
      actual_sha256: evidence.sha256,
      matched: true,
      verified_at: '2026-11-26T10:06:00Z',
      limitations: [],
    });
    mocks.decisionMock.mockResolvedValue({ ...pendingRequest, status: 'approved' });
    mocks.executeMock.mockResolvedValue({
      id: 'execution-1',
      approval_id: 'approval-2',
      incident_id: 'incident-1',
      playbook_id: 'playbook-1',
      mode: 'simulation',
      status: 'succeeded',
      started_at: '2026-11-26T10:11:00Z',
      finished_at: '2026-11-26T10:11:01Z',
      result: { simulated: true },
      rollback_detail: null,
      actor_user_id: null,
      created_at: '2026-11-26T10:11:00Z',
      limitations: ['No live action was performed.'],
    });

    renderPage(<IncidentDetailPage />);

    expect(await screen.findByText('Confirmed in synthetic fixture.')).toBeInTheDocument();
    expect(screen.getByText('Incident opened')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Verify' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Simulate account lock' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Verify' }));
    await waitFor(() =>
      expect(mocks.verifyMock).toHaveBeenCalledWith(expect.anything(), 'evidence-1'),
    );
    expect(await screen.findByTestId('verification-result')).toHaveTextContent('matched');

    await user.click(screen.getAllByRole('button', { name: 'Approve' })[0]);
    await waitFor(() =>
      expect(mocks.decisionMock).toHaveBeenCalledWith(expect.anything(), 'approval-1', {
        decision: 'approve',
      }),
    );

    await user.click(screen.getByRole('button', { name: 'Execute simulation' }));
    await waitFor(() =>
      expect(mocks.executeMock).toHaveBeenCalledWith(expect.anything(), 'approval-2'),
    );
    expect(await screen.findByText(/Diagnostic simulation result/)).toBeInTheDocument();
  });
});
