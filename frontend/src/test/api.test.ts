import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, queryString, request, setAccessToken } from '../lib/api';

afterEach(() => { vi.unstubAllGlobals(); setAccessToken(null); });
describe('API contract and errors', () => {
  it('uses OAuth2 form encoding, not JSON', async () => { const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ access_token: 'test-only', expires_in: 60 }), { status: 200 })); vi.stubGlobal('fetch', fetcher); await api.login('alice', 'not-a-real-password'); const [, init] = fetcher.mock.calls[0] as [string, RequestInit]; expect(init.body).toBeInstanceOf(URLSearchParams); expect((init.headers as Headers).has('Content-Type')).toBe(false); });
  it('clears the in-memory token and emits expiry on authenticated 401', async () => { const expired = vi.fn(); window.addEventListener('cinematch:expired', expired); vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 }))); setAccessToken('test-only'); await expect(request('/auth/me')).rejects.toMatchObject({ status: 401 }); expect(expired).toHaveBeenCalledOnce(); window.removeEventListener('cinematch:expired', expired); });
  it.each([404, 409, 422, 429, 503])('exposes HTTP %i instead of substituting data', async status => { vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status }))); await expect(request('/movies')).rejects.toBeInstanceOf(ApiError); });
  it('reports unreachable backend', async () => { vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline'))); await expect(request('/movies')).rejects.toMatchObject({ status: 0 }); });
  it('uses repeated genre params and encodes search safely', () => { const query = queryString({ genres: ['Action', 'Drama'], search: 'A & B', page: 2 }); expect(new URLSearchParams(query).getAll('genres')).toEqual(['Action', 'Drama']); expect(new URLSearchParams(query).get('search')).toBe('A & B'); });
});
