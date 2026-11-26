import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { AIInvestigationPage } from '@/features/ai/AIInvestigationPage';

const mocks = vi.hoisted(() => ({
  investigations: vi.fn(),
  createInvestigation: vi.fn(),
  investigationDetail: vi.fn(),
  modelConfigurations: vi.fn(),
  updateModelConfiguration: vi.fn(),
  qualityChecks: vi.fn(),
  runQualityCheck: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['ai.read', 'ai.invoke'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    investigations: mocks.investigations,
    createInvestigation: mocks.createInvestigation,
    investigationDetail: mocks.investigationDetail,
    modelConfigurations: mocks.modelConfigurations,
    updateModelConfiguration: mocks.updateModelConfiguration,
    qualityChecks: mocks.qualityChecks,
    runQualityCheck: mocks.runQualityCheck,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const run = {
  id: 'run-1',
  subject_type: 'identity',
  subject_id: '00000000-0000-4000-8000-000000000001',
  status: 'completed',
  provider: 'ollama',
  model_name: 'qwen2.5:7b-instruct',
  request_sha256: 'a'.repeat(64),
  response: {
    summary: 'Fixture explanation',
    severity_rationale: 'Repeated failures were observed.',
    evidence: [{ type: 'event', id: 'event-1' }],
    mitre_mapping: [{ technique_id: 'T1110', rationale: 'Fixture mapping' }],
    confidence: 0.72,
    confidence_basis: 'Fixture basis',
    missing_evidence: [],
    investigation_steps: ['Review event-1'],
    recommended_actions: [
      {
        type: 'review_identity',
        rationale: 'Analyst should review the identity.',
        evidence_refs: ['event-1'],
      },
    ],
    limitations: ['Model-generated only'],
  },
  error: null,
  created_by: null,
  created_at: '2026-11-26T10:00:00Z',
  finished_at: '2026-11-26T10:00:01Z',
  model_generated: true,
  limitations: ['No response action was taken.'],
};

const qualityItem = {
  id: 'quality-1',
  run_id: 'run-1',
  method_version: 'phase10-quality-v1',
  status: 'needs_review',
  checks: [
    {
      code: 'missing_evidence_disclosed',
      passed: false,
      detail: 'The stored output does not disclose missing authentication events.',
    },
  ],
  recommendations: ['Collect additional authentication telemetry before review.'],
  created_at: '2026-11-26T10:00:02Z',
  limitations: ['Quality checks do not create evidence.'],
};

describe('Phase 10 investigation quality panel', () => {
  it('shows deterministic check codes and recommendations without creating evidence', async () => {
    const user = userEvent.setup();
    mocks.investigations.mockResolvedValue({
      items: [run],
      next_cursor: null,
      limitations: [],
    });
    mocks.modelConfigurations.mockResolvedValue({ items: [], limitations: [] });
    mocks.investigationDetail.mockResolvedValue(run);
    mocks.qualityChecks.mockResolvedValue({
      items: [qualityItem],
      next_cursor: null,
      limitations: [],
    });
    mocks.runQualityCheck.mockResolvedValue(qualityItem);

    renderPage(<AIInvestigationPage />);

    await waitFor(() => expect(mocks.investigations).toHaveBeenCalled());
    await user.click(await screen.findByRole('button', { name: 'View' }));

    expect(await screen.findByText('missing_evidence_disclosed')).toBeInTheDocument();
    expect(
      screen.getByText('Collect additional authentication telemetry before review.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Quality checks do not create evidence.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Run quality check' }));

    await waitFor(() =>
      expect(mocks.runQualityCheck).toHaveBeenCalledWith(
        expect.objectContaining({ accessToken: 'access-token' }),
        'run-1',
      ),
    );
  });
});
