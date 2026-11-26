import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import {
  AuthContext,
  type AuthContextValue,
  type AuthDenial,
  type AuthMfaOperations,
} from '@/features/auth/authContext';
import { DEFAULT_REFRESH_TTL_SECONDS } from '@/config';
import { formatApiError } from '@/lib/apiErrors';
import { clearCsrfToken, readCsrfToken, writeCsrfToken } from '@/lib/session';
import { ApiError, api, setApiAuthHandlers, type SessionTokens } from '@/services/api';
import { isMfaChallengeResult } from '@/types/api';
import type {
  LoginResult,
  MfaChallengePayload,
  MfaChallengeResponse,
  MfaDisablePayload,
  MfaEnrollPayload,
  MfaResetPayload,
  TokenResponse,
  UserView,
} from '@/types/api';

interface AuthProviderProps {
  children: ReactNode;
}

function isSafeMethod(method: string): boolean {
  return method === 'GET' || method === 'HEAD' || method === 'OPTIONS';
}

export function AuthProvider({ children }: AuthProviderProps) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthContextValue['status']>('loading');
  const [user, setUser] = useState<UserView | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [denial, setDenial] = useState<AuthDenial | null>(null);
  const [mfaChallenge, setMfaChallenge] = useState<MfaChallengeResponse | null>(null);
  const refreshPromise = useRef<Promise<SessionTokens | null> | null>(null);

  const tokens = useMemo<SessionTokens>(
    () => ({ accessToken, csrfToken }),
    [accessToken, csrfToken],
  );

  const applyTokens = useCallback((result: TokenResponse) => {
    setAccessToken(result.access_token);
    setCsrfToken(result.csrf_token);
    setUser(result.user);
    setStatus('authenticated');
    setDenial(null);
    setMfaChallenge(null);
    writeCsrfToken(result.csrf_token, result.expires_in || DEFAULT_REFRESH_TTL_SECONDS);
  }, []);

  const clearSession = useCallback(() => {
    setAccessToken(null);
    setCsrfToken(null);
    setUser(null);
    setStatus('unauthenticated');
    setDenial(null);
    setMfaChallenge(null);
    clearCsrfToken();
    queryClient.clear();
  }, [queryClient]);

  const performRefresh = useCallback(async (): Promise<SessionTokens | null> => {
    const csrf = csrfToken ?? readCsrfToken();
    if (!csrf) {
      clearSession();
      return null;
    }
    if (refreshPromise.current) {
      return refreshPromise.current;
    }
    const pending = (async () => {
      try {
        const result = await api.refresh(csrf);
        applyTokens(result);
        return { accessToken: result.access_token, csrfToken: result.csrf_token };
      } catch {
        clearSession();
        return null;
      } finally {
        refreshPromise.current = null;
      }
    })();
    refreshPromise.current = pending;
    return pending;
  }, [applyTokens, clearSession, csrfToken]);

  const refresh = useCallback(async () => {
    await performRefresh();
  }, [performRefresh]);

  const login = useCallback(
    async (email: string, password: string): Promise<LoginResult> => {
      const result = await api.login({ email, password });
      if (isMfaChallengeResult(result)) {
        setDenial(null);
        setMfaChallenge(result);
        return result;
      }
      queryClient.clear();
      applyTokens(result);
      return result;
    },
    [applyTokens, queryClient],
  );

  const completeMfaChallenge = useCallback(
    async (payload: MfaChallengePayload) => {
      if (!mfaChallenge || payload.challenge_token !== mfaChallenge.challenge_token) {
        throw new ApiError(
          400,
          'auth.mfa_challenge_expired',
          'The verification challenge expired.',
        );
      }
      const result = await api.challengeMfa(payload);
      queryClient.clear();
      applyTokens(result);
    },
    [applyTokens, mfaChallenge, queryClient],
  );

  const cancelMfaChallenge = useCallback(() => {
    setMfaChallenge(null);
  }, []);

  const clearDenial = useCallback(() => {
    setDenial(null);
  }, []);

  const mfa = useMemo<AuthMfaOperations>(
    () => ({
      status: () => api.mfaStatus(tokens),
      enroll: (payload?: MfaEnrollPayload) => api.enrollMfa(tokens, payload),
      activate: (code: string) => api.activateMfa(tokens, code),
      disable: (payload: MfaDisablePayload) => api.disableMfa(tokens, payload),
      regenerateRecoveryCodes: (code: string) => api.regenerateMfaRecoveryCodes(tokens, code),
      resetUser: (userId: string, payload: MfaResetPayload) =>
        api.resetUserMfa(tokens, userId, payload),
    }),
    [tokens],
  );

  const logout = useCallback(async () => {
    try {
      if (accessToken) {
        await api.logout({ accessToken, csrfToken });
      }
    } finally {
      clearSession();
    }
  }, [accessToken, clearSession, csrfToken]);

  const handleUnauthorized = useCallback(
    async (_error: ApiError, request: { method: string; path: string }) => {
      if (!isSafeMethod(request.method)) {
        clearSession();
        return null;
      }
      return performRefresh();
    },
    [clearSession, performRefresh],
  );

  const handleForbidden = useCallback(
    (error: ApiError, request: { method: string; path: string }) => {
      setDenial({
        code: error.code || 'authz.function_denied',
        message: formatApiError(error),
        path: request.path,
      });
    },
    [],
  );

  useEffect(() => {
    setApiAuthHandlers({ onUnauthorized: handleUnauthorized, onForbidden: handleForbidden });
    return () => setApiAuthHandlers(null);
  }, [handleForbidden, handleUnauthorized]);

  useEffect(() => {
    let cancelled = false;
    const csrf = readCsrfToken();
    if (!csrf) {
      void Promise.resolve().then(() => {
        if (!cancelled) {
          setStatus('unauthenticated');
        }
      });
      return () => {
        cancelled = true;
      };
    }

    void (async () => {
      try {
        const result = await api.refresh(csrf);
        if (!cancelled) {
          applyTokens(result);
        }
      } catch {
        if (!cancelled) {
          clearSession();
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [applyTokens, clearSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      tokens,
      denial,
      mfaChallenge,
      login,
      completeMfaChallenge,
      cancelMfaChallenge,
      mfa,
      clearDenial,
      logout,
      refresh,
    }),
    [
      status,
      user,
      tokens,
      denial,
      mfaChallenge,
      login,
      completeMfaChallenge,
      cancelMfaChallenge,
      mfa,
      clearDenial,
      logout,
      refresh,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
