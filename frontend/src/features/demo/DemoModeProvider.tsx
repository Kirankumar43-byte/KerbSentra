import { useEffect, useMemo, useState, type ReactNode } from 'react';

import { DEMO_MODE_ENABLED } from '@/config';

import { DemoModeContext } from './demoModeContext';

const DEMO_STORAGE_KEY = 'kerbsentra.demo-mode';

function readStoredPreference(): boolean {
  if (DEMO_MODE_ENABLED) return true;
  try {
    return window.localStorage.getItem(DEMO_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function DemoModeProvider({ children }: { children: ReactNode }) {
  const [enabled, setEnabled] = useState(readStoredPreference);

  useEffect(() => {
    try {
      window.localStorage.setItem(DEMO_STORAGE_KEY, String(enabled));
    } catch {
      return;
    }
  }, [enabled]);

  const value = useMemo(() => ({ enabled, setEnabled }), [enabled]);
  return <DemoModeContext.Provider value={value}>{children}</DemoModeContext.Provider>;
}
