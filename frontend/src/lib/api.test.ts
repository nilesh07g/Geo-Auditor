import { describe, expect, it, vi } from 'vitest';
import { ApiError, requestAuthenticated } from './api';

describe('requestAuthenticated', () => {
  it('sends the access token as a bearer token', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(requestAuthenticated('/api/audits', 'access-token')).resolves.toEqual({
      items: [],
    });

    expect(fetchMock.mock.calls[0]?.[0]).toMatch(/\/api\/audits$/);
    const requestOptions = fetchMock.mock.calls[0]?.[1];
    expect(new Headers(requestOptions?.headers).get('Authorization'))
      .toBe('Bearer access-token');
  });

  it('surfaces the API detail message and status for failed responses', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: 'Session expired.' }), { status: 401 })
      )
    );

    await expect(requestAuthenticated('/api/audits', 'access-token')).rejects.toMatchObject({
      name: 'ApiError',
      message: 'Session expired.',
      status: 401,
    } satisfies Partial<ApiError>);
  });

  it('rejects a missing access token before making a request', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    expect(() => requestAuthenticated('/api/audits', '')).toThrow(
      'An authenticated session is required for this request.'
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
