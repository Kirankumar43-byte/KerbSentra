import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { DetectionWorkbenchPage } from '@/features/detections/DetectionWorkbenchPage';

const mocks = vi.hoisted(() => ({
  detectionWorkbench: vi.fn(),
  feedbackReviews: vi.fn(),
  reviewFeedback: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: {
      permissions: ['rules.read', 'rules.write', 'telemetry.read'],
    },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    detectionWorkbench: mocks.detectionWorkbench,
    feedbackReviews: mocks.feedbackReviews,
    reviewFeedback: mocks.reviewFeedback,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const review = {
  id: 'review-1',
  feedback_id: 'feedback-1',
  alert_id: 'alert-1',
  feedback_label: 'false_positive',
  feedback_reason: 'Expected behaviour for fixture account.',
  rule_key: 'WIN-LOGON-FAILURE',
  rule_version: '1.0.0',
  version_id: 'version-1',
  status: 'open',
  reason: null,
  reviewed_by: null,
  created_at: '2026-11-26T10:00:00Z',
  updated_at: '2026-11-26T10:00:00Z',
};

const workbench = {
  coverage_categories: { covered: 3, partial: 1, untested: 0, missing_telemetry: 2 },
  coverage_rules: [
    {
      rule_id: 'rule-1',
      rule_key: 'WIN-LOGON-FAILURE',
      version_id: 'version-1',
      version: '1.0.0',
      category: 'missing_telemetry',
      reason_code: 'missing_telemetry:source_not_configured',
      reason: 'Wazuh telemetry is not configured.',
      evidence_refs: ['health-1'],
    },
  ],
  telemetry_gaps: [
    {
      source_id: null,
      source_name: null,
      source_type: 'wazuh',
      status: 'source_not_configured',
      gap_type: 'missing_source',
      affected_rules: ['WIN-LOGON-FAILURE'],
      observed_at: null,
    },
  ],
  feedback_reviews: [review],
  limitations: ['Coverage is derived from stored rules and telemetry health.'],
};

describe('Detection workbench page', () => {
  it('displays coverage categories and telemetry-gap context', async () => {
    mocks.detectionWorkbench.mockResolvedValue(workbench);
    mocks.feedbackReviews.mockResolvedValue({
      items: [review],
      next_cursor: null,
      limitations: [],
    });
    mocks.reviewFeedback.mockResolvedValue(review);

    renderPage(<DetectionWorkbenchPage />);

    expect(await screen.findByText('Missing telemetry')).toBeInTheDocument();
    expect(
      screen.getByText(
        /missing_telemetry:source_not_configured: Wazuh telemetry is not configured\./,
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText('WIN-LOGON-FAILURE').length).toBeGreaterThan(0);
    expect(screen.getByText('source_not_configured')).toBeInTheDocument();
  });

  it('records a review decision without mutating a rule in the UI', async () => {
    const user = userEvent.setup();
    mocks.detectionWorkbench.mockResolvedValue(workbench);
    mocks.feedbackReviews.mockResolvedValue({
      items: [review],
      next_cursor: null,
      limitations: [],
    });
    mocks.reviewFeedback.mockResolvedValue(review);

    renderPage(<DetectionWorkbenchPage />);

    await user.selectOptions(await screen.findByLabelText('Decision'), 'rule_change_proposed');
    await user.type(screen.getByLabelText('Reason'), 'Review through immutable version workflow.');
    await user.click(screen.getByRole('button', { name: 'Record review' }));

    await waitFor(() =>
      expect(mocks.reviewFeedback).toHaveBeenCalledWith(
        expect.objectContaining({ accessToken: 'access-token' }),
        review.feedback_id,
        {
          decision: 'rule_change_proposed',
          reason: 'Review through immutable version workflow.',
        },
      ),
    );
  });
});
