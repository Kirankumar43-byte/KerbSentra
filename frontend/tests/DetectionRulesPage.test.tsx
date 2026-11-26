import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DetectionRulesPage } from '@/features/detections/DetectionRulesPage';

const mocks = vi.hoisted(() => ({
  rulesMock: vi.fn(),
  validateMock: vi.fn(),
  createMock: vi.fn(),
  sigmaMock: vi.fn(),
  versionMock: vi.fn(),
  updateMock: vi.fn(),
  runTestsMock: vi.fn(),
  replayMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['rules.read', 'rules.write', 'rules.replay'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    rules: mocks.rulesMock,
    validateRule: mocks.validateMock,
    createRule: mocks.createMock,
    importSigmaRule: mocks.sigmaMock,
    createRuleVersion: mocks.versionMock,
    updateRule: mocks.updateMock,
    runRuleTests: mocks.runTestsMock,
    replayRule: mocks.replayMock,
  },
}));

const rule = {
  id: 'rule-1',
  key: 'KS-WIN-010',
  title: 'Failed logon burst',
  description: 'Detects repeated failed logons.',
  status: 'active',
  created_at: '2026-11-25T10:00:00Z',
  updated_at: '2026-11-25T11:00:00Z',
  versions: [
    {
      id: 'version-1',
      rule_id: 'rule-1',
      version: '1.0.0',
      severity: 'high',
      rationale: 'Synthetic validation.',
      false_positive_notes: 'Known test activity.',
      source_type: 'native',
      definition: {},
      sigma_source: null,
      sigma_sha256: null,
      provenance: {},
      mitre_techniques: [{ id: 'T1110', name: 'Brute Force' }],
      enabled: true,
      published_at: '2026-11-25T10:00:00Z',
      created_at: '2026-11-25T10:00:00Z',
      tests: [{ id: 'test-1' }],
    },
  ],
  latest_version: {
    id: 'version-1',
    rule_id: 'rule-1',
    version: '1.0.0',
    severity: 'high',
    rationale: 'Synthetic validation.',
    false_positive_notes: 'Known test activity.',
    source_type: 'native',
    definition: {},
    sigma_source: null,
    sigma_sha256: null,
    provenance: {},
    mitre_techniques: [{ id: 'T1110', name: 'Brute Force' }],
    enabled: true,
    published_at: '2026-11-25T10:00:00Z',
    created_at: '2026-11-25T10:00:00Z',
    tests: [{ id: 'test-1' }],
  },
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <DetectionRulesPage />
    </QueryClientProvider>,
  );
}

describe('DetectionRulesPage', () => {
  afterEach(() => {
    for (const mock of Object.values(mocks)) {
      mock.mockReset();
    }
  });

  it('renders the API-backed rule catalog', async () => {
    mocks.rulesMock.mockResolvedValue({ items: [rule] });

    renderPage();

    expect(await screen.findByText('Failed logon burst')).toBeInTheDocument();
    expect(screen.getByText('KS-WIN-010')).toBeInTheDocument();
    expect(screen.getByText('T1110')).toBeInTheDocument();
  });

  it('runs fixture tests and replays stored events', async () => {
    const user = userEvent.setup();
    mocks.rulesMock.mockResolvedValue({ items: [rule] });
    mocks.runTestsMock.mockResolvedValue({
      rule_id: 'rule-1',
      results: [
        {
          test_id: 'test-1',
          name: 'KS-WIN-010.positive',
          kind: 'positive',
          passed: true,
          result: 'matched',
          reason: null,
          alert_count: 1,
        },
      ],
    });
    mocks.replayMock.mockResolvedValue({
      replay_id: 'replay-1',
      start: '2026-11-25T10:00:00Z',
      end: '2026-11-25T11:00:00Z',
      events_evaluated: 3,
      rules_evaluated: 1,
      alerts_created: 1,
      alerts_suppressed: 0,
      results: [],
    });

    renderPage();
    await screen.findByText('Failed logon burst');
    await user.click(screen.getByRole('button', { name: 'Inspect' }));
    await user.click(screen.getByRole('button', { name: 'Run tests' }));

    expect(await screen.findByText('KS-WIN-010.positive')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Replay' }));

    expect(await screen.findByText('Events evaluated')).toBeInTheDocument();
    expect(mocks.replayMock).toHaveBeenCalled();
  });

  it('validates before creating a native rule', async () => {
    const user = userEvent.setup();
    mocks.rulesMock.mockResolvedValue({ items: [rule] });
    mocks.validateMock.mockResolvedValue({ valid: true, errors: [] });
    mocks.createMock.mockResolvedValue(rule);

    renderPage();
    await screen.findByText('Failed logon burst');
    await user.click(screen.getByRole('button', { name: 'New native rule' }));
    await user.type(screen.getByLabelText('Rule key'), 'KS-CUSTOM-002');
    await user.type(screen.getByLabelText('Title'), 'Custom rule');
    await user.type(screen.getByLabelText('Description'), 'Custom rule description.');
    await user.type(screen.getByLabelText('Rationale'), 'Synthetic validation rule.');
    await user.type(screen.getByLabelText('False-positive notes'), 'Known test activity.');
    await user.click(screen.getByRole('button', { name: 'Validate and create' }));

    await waitFor(() => {
      expect(mocks.validateMock).toHaveBeenCalled();
      expect(mocks.createMock).toHaveBeenCalled();
    });
  });
});
