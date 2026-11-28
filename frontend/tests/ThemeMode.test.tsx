import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import { ThemeToggle } from '@/components/common/ThemeToggle';
import { ThemeModeProvider } from '@/features/theme/ThemeModeProvider';
import { useThemeMode } from '@/features/theme/themeContext';

function ModeProbe() {
  const { mode } = useThemeMode();
  return <span data-testid="theme-mode">{mode}</span>;
}

function renderTheme() {
  return render(
    <ThemeModeProvider>
      <ModeProbe />
      <ThemeToggle />
    </ThemeModeProvider>,
  );
}

describe('theme mode', () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
    document.documentElement.style.removeProperty('color-scheme');
  });

  it('defaults to the dark SOC theme', () => {
    renderTheme();

    expect(screen.getByTestId('theme-mode')).toHaveTextContent('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeInTheDocument();
  });

  it('ignores an invalid stored theme and falls back to dark SOC', () => {
    window.localStorage.setItem('kerbsentra.theme', 'high-contrast');

    renderTheme();

    expect(screen.getByTestId('theme-mode')).toHaveTextContent('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
  });

  it('toggles themes and persists the selection', async () => {
    const user = userEvent.setup();
    const view = renderTheme();

    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }));

    expect(screen.getByTestId('theme-mode')).toHaveTextContent('light');
    expect(document.documentElement.dataset.theme).toBe('light');
    expect(document.documentElement.style.colorScheme).toBe('light');
    expect(window.localStorage.getItem('kerbsentra.theme')).toBe('light');

    view.unmount();
    renderTheme();

    expect(screen.getByTestId('theme-mode')).toHaveTextContent('light');
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument();
  });
});
