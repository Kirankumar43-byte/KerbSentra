export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');

const configuredTimeout = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? '10000');

export const API_TIMEOUT_MS =
  Number.isFinite(configuredTimeout) && configuredTimeout > 0 ? configuredTimeout : 10000;

export const CSRF_HEADER_NAME = 'X-CSRF-Token';
export const CSRF_COOKIE_NAME = 'kerbsentra_csrf';
export const DEFAULT_REFRESH_TTL_SECONDS = 604800;
export const DEMO_MODE_ENABLED = import.meta.env.VITE_DEMO_MODE === 'true';
