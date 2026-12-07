export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '');

export class ApiError extends Error {
  readonly status: number;

  constructor(
    message: string,
    status: number
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function getErrorMessage(responseText: string, status: number): string {
  if (!responseText) return `Request failed with status ${status}.`;

  try {
    const payload: unknown = JSON.parse(responseText);
    if (
      typeof payload === 'object'
      && payload !== null
      && 'detail' in payload
      && typeof payload.detail === 'string'
    ) {
      return payload.detail;
    }
  } catch {
    return responseText;
  }

  return responseText;
}

async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  if (!response.ok) {
    const responseText = await response.text();
    throw new ApiError(getErrorMessage(responseText, response.status), response.status);
  }
  return (await response.json()) as T;
}

async function requestNoContent(path: string, options?: RequestInit): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  if (!response.ok) {
    const responseText = await response.text();
    throw new ApiError(getErrorMessage(responseText, response.status), response.status);
  }
}

export interface ApiHealth {
  status: string;
  version: string;
}

export function getApiHealth(): Promise<ApiHealth> {
  return requestJson<ApiHealth>('/health');
}

export function requestAuthenticated<T>(
  path: string,
  accessToken: string,
  options: RequestInit = {}
): Promise<T> {
  if (!accessToken) {
    throw new Error('An authenticated session is required for this request.');
  }

  const headers = new Headers(options.headers);
  headers.set('Authorization', `Bearer ${accessToken}`);
  if (typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  return requestJson<T>(path, { ...options, headers });
}

export function requestAuthenticatedNoContent(
  path: string,
  accessToken: string,
  options: RequestInit = {}
): Promise<void> {
  if (!accessToken) {
    throw new Error('An authenticated session is required for this request.');
  }

  const headers = new Headers(options.headers);
  headers.set('Authorization', `Bearer ${accessToken}`);
  if (typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  return requestNoContent(path, { ...options, headers });
}
