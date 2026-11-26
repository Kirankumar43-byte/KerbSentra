import { createContext, useContext } from 'react';

export interface DemoModeContextValue {
  enabled: boolean;
  setEnabled: (enabled: boolean) => void;
}

export const DemoModeContext = createContext<DemoModeContextValue>({
  enabled: false,
  setEnabled: () => undefined,
});

export function useDemoMode(): DemoModeContextValue {
  return useContext(DemoModeContext);
}
