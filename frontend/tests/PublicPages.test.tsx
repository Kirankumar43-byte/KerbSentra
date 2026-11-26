import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { DemoPage } from '@/pages/DemoPage';
import { HomePage } from '@/pages/HomePage';

function renderPage(page: ReactNode) {
  return render(<MemoryRouter>{page}</MemoryRouter>);
}

describe('public marketing pages', () => {
  it('renders the exact hero and clearly labeled demo statistics on the homepage', () => {
    renderPage(<HomePage />);

    expect(
      screen.getByRole('heading', {
        name: 'Defend Identity. Detect Threats. Secure Your Enterprise.',
      }),
    ).toBeInTheDocument();
    expect(screen.getAllByText('DEMO DATA').length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: /Open Security Console/ })).toHaveAttribute(
      'href',
      '/dashboard',
    );
  });

  it('renders synthetic records and explicit demo labeling on the demo page', () => {
    renderPage(<DemoPage />);

    expect(screen.getAllByText('DEMO DATA').length).toBeGreaterThan(0);
    expect(screen.getByRole('table', { name: 'Demo identity records' })).toBeInTheDocument();
    expect(screen.getByText(/Every identity, endpoint, event/)).toBeInTheDocument();
  });
});
