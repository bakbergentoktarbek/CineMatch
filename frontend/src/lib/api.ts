import type { Movie, Page, ModelName, Recommendations, User, Token, Profile, Preferences, Rating, CollectionItem, CollectionKind, Similar, Prediction, Statistics, DemoProfile, DemoResult } from './types';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
let accessToken: string | null = null;
export function setAccessToken(value: string | null) { accessToken = value; }
export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); this.name = 'ApiError'; }
}
const errors: Record<number, string> = { 401: 'Сессия аяқталды. Қайта кіріңіз.', 404: 'Ештеңе табылмады.', 409: 'Жазба бұрыннан бар немесе фильм бағаланған.', 422: 'Енгізілген деректерді тексеріңіз.', 429: 'Сұрау тым көп. Бір минут күтіңіз.', 503: 'Ұсынымдар сервисі уақытша қолжетімсіз. Қайта көріңіз.', 413: 'Сұрау көлемі тым үлкен.' };
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  if (options.body && !(options.body instanceof URLSearchParams)) headers.set('Content-Type', 'application/json');
  let response: Response;
  try { response = await fetch(`${API_BASE}/api${path}`, { ...options, headers }); }
  catch (error) { if (error instanceof DOMException && error.name === 'AbortError') throw error; throw new ApiError(0, 'Сервермен байланыс орнатылмады. Backend іске қосылғанын тексеріңіз.'); }
  if (!response.ok) {
    if (response.status === 401 && accessToken) { accessToken = null; window.dispatchEvent(new Event('cinematch:expired')); }
    const payload: unknown = await response.json().catch(() => null);
    let message = errors[response.status] || 'Сұрау орындалмады. Қайта көріңіз.';
    if (payload && typeof payload === 'object' && 'detail' in payload && typeof payload.detail === 'string') {
      const detail = payload.detail;
      const known: Record<string, string> = { 'Email or username already registered': 'Бұл пайдаланушы аты немесе email бос емес.', 'Incorrect username/email or password': 'Логин немесе құпиясөз қате.', 'Movie already rated; delete its rating before requesting an unseen-movie prediction': 'Бұл фильмге баға қойғансыз.', 'Unknown preferred genre': 'Белгісіз жанр.' };
      message = known[detail] || message;
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export function queryString(values: Record<string, string | number | string[] | undefined>): string {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => { if (Array.isArray(value)) value.forEach(v => params.append(key, v)); else if (value !== undefined && value !== '') params.set(key, String(value)); });
  return params.size ? `?${params}` : '';
}
export const api = {
  movies: (params: Record<string, string | number | string[] | undefined> = {}, signal?: AbortSignal) => request<Page<Movie>>(`/movies${queryString(params)}`, { signal }),
  movie: (id: number) => request<Movie>(`/movies/${id}`),
  genres: () => request<string[]>('/movies/genres'),
  popular: () => request<Page<Movie>>('/movies/popular?page_size=12'),
  similar: (id: number) => request<Similar[]>(`/movies/${id}/similar?limit=8`),
  me: () => request<User>('/auth/me'),
  register: (body: { username: string; email: string; password: string }) => request<User>('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login: (username: string, password: string) => request<Token>('/auth/login', { method: 'POST', body: new URLSearchParams({ username, password }) }),
  profile: () => request<Profile>('/users/me/profile'),
  preferences: () => request<Preferences>('/users/me/preferences'),
  savePreferences: (value: Preferences) => request<Preferences>('/users/me/preferences', { method: 'PUT', body: JSON.stringify(value) }),
  statistics: () => request<Statistics>('/users/me/statistics'),
  ratings: (page = 1) => request<Page<Rating>>(`/ratings?page=${page}&page_size=20`),
  rate: (id: number, rating: number, exists: boolean) => request<Rating>(exists ? `/ratings/${id}` : '/ratings', { method: exists ? 'PUT' : 'POST', body: JSON.stringify(exists ? { rating } : { movie_id: id, rating }) }),
  deleteRating: (id: number) => request<void>(`/ratings/${id}`, { method: 'DELETE' }),
  recommend: (model: ModelName, top_n = 10) => request<Recommendations>(`/recommendations${queryString({ model, top_n })}`),
  predict: (id: number, model: ModelName) => request<Prediction>(`/recommendations/predict/${id}?model=${model}`),
  collection: async (kind: CollectionKind, signal?: AbortSignal): Promise<CollectionItem[]> => {
    // Only a user's own saved list, fetched through existing paginated endpoints.
    const first = await request<Page<CollectionItem>>(`/${kind}?page_size=100`, { signal });
    const items = [...first.items];
    for (let page = 2; items.length < first.total; page++) {
      const next = await request<Page<CollectionItem>>(`/${kind}?page_size=100&page=${page}`, { signal });
      if (!next.items.length) break;
      items.push(...next.items);
    }
    return items;
  },
  toggleCollection: (kind: CollectionKind, id: number, remove: boolean) => request<CollectionItem | void>(`/${kind}/${id}`, { method: remove ? 'DELETE' : 'POST' }),
  demo: (first: DemoProfile, second: DemoProfile) => request<DemoResult>('/demo/compare-profiles', { method: 'POST', body: JSON.stringify({ first, second }) }),
};
