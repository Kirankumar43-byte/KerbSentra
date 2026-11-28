import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { DemoModeProvider } from '@/features/demo/DemoModeProvider';
import { useDemoMode } from '@/features/demo/demoModeContext';

function DemoProbe() {
  const { enabled, setEnabled } = useDemoMode();
  return (
    <button type="button" aria-pressed={enabled} onClick={() => setEnabled(!enabled)}>
      {enabled ? 'Demo on' : 'Demo off'}
    </button>
  );
}

function renderDemoMode() {
  return render(
    <DemoModeProvider>
      <DemoProbe />
    </DemoModeProvider>,
  );
}

describe('demo mode', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('starts off and switches safely without backend data', async () => {
    const user = userEvent.setup();
    renderDemoMode();

    expect(screen.getByRole('button', { name: 'Demo off' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );

    await user.click(screen.getByRole('button', { name: 'Demo off' }));

    expect(screen.getByRole('button', { name: 'Demo on' })).toHaveAttribute('aria-pressed', 'true');
    expect(window.localStorage.getItem('kerbsentra.demo-mode')).toBe('true');
  });

  it('persists the selected mode across remounts', async () => {
    const user = userEvent.setup();
    const view = renderDemoMode();

    await user.click(screen.getByRole('button', { name: 'Demo off' }));
    view.unmount();

    renderDemoMode();
    expect(screen.getByRole('button', { name: 'Demo on' })).toHaveAttribute('aria-pressed', 'true');
  });
});
