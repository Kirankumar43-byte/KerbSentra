import { createContext } from 'react';

import type { SessionTokens } from '@/services/api';
import type {
  LoginResult,
  MfaActivationResponse,
  MfaAdminResetResponse,
  MfaChallengePayload,
  MfaChallengeResponse,
  MfaDisablePayload,
  MfaDisableResponse,
  MfaEnrollPayload,
  MfaEnrollResponse,
  MfaRecoveryRegenerateResponse,
  MfaResetPayload,
  MfaStatus,
  UserView,
} from '@/types/api';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated';

export interface AuthDenial {
  code: string;
  message: string;
  path: string;
}

export interface AuthMfaOperations {
  status: (this: void) => Promise<MfaStatus>;
  enroll: (this: void, payload?: MfaEnrollPayload) => Promise<MfaEnrollResponse>;
  activate: (this: void, code: string) => Promise<MfaActivationResponse>;
  disable: (this: void, payload: MfaDisablePayload) => Promise<MfaDisableResponse>;
  regenerateRecoveryCodes: (this: void, code: string) => Promise<MfaRecoveryRegenerateResponse>;
  resetUser: (
    this: void,
    userId: string,
    payload: MfaResetPayload,
  ) => Promise<MfaAdminResetResponse>;
}

export interface AuthContextValue {
  status: AuthStatus;
  user: UserView | null;
  tokens: SessionTokens;
  denial: AuthDenial | null;
  mfaChallenge: MfaChallengeResponse | null;
  login: (this: void, email: string, password: string) => Promise<LoginResult>;
  completeMfaChallenge: (this: void, payload: MfaChallengePayload) => Promise<void>;
  cancelMfaChallenge: (this: void) => void;
  mfa: AuthMfaOperations;
  clearDenial: (this: void) => void;
  logout: (this: void) => Promise<void>;
  refresh: (this: void) => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
