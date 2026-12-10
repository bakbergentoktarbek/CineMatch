import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from './api';
import { useAuth } from './auth';
import { useToast } from '../components/UI';
import type { CollectionKind } from './types';

export function usePersonal() { const { user } = useAuth(); return useQuery({ queryKey: ['profile', user?.id], queryFn: api.profile, enabled: !!user }); }
export function useCollection(kind: CollectionKind) { const { user } = useAuth(); return useQuery({ queryKey: ['collection', user?.id, kind], queryFn: ({ signal }) => api.collection(kind, signal), enabled: !!user }); }
export function usePersonalInvalidation() { const client = useQueryClient(); return () => Promise.all(['profile', 'statistics', 'ratings', 'recommendations', 'prediction'].map(key => client.invalidateQueries({ queryKey: [key] }))); }
export function useRateMovie(id: number) { const profile = usePersonal(); const invalidate = usePersonalInvalidation(); const toast = useToast(); return useMutation({ mutationFn: (rating: number) => api.rate(id, rating, !!profile.data?.ratings.some(r => r.movie_id === id)), onSuccess: async () => { await invalidate(); toast('Баға сақталды. Ұсынымдар жаңартылды.'); }, onError: async error => { await invalidate(); toast(error.message, 'error'); } }); }
export function useCollectionToggle(kind: CollectionKind, id: number) { const list = useCollection(kind); const { user } = useAuth(); const client = useQueryClient(); const toast = useToast(); const selected = !!list.data?.some(row => row.movie.movie_id === id); const mutation = useMutation({ mutationFn: () => api.toggleCollection(kind, id, selected), onSuccess: () => toast(selected ? 'Фильм жинақтан алынып тасталды' : kind === 'favorites' ? 'Таңдаулыға қосылды' : 'Көру тізіміне қосылды'), onError: error => toast(error instanceof ApiError && error.status === 409 ? 'Фильм жинақта сақталған' : error.message, 'error'), onSettled: () => client.invalidateQueries({ queryKey: ['collection', user?.id, kind] }) }); return { selected, loading: list.isLoading || mutation.isPending, toggle: mutation.mutate }; }
