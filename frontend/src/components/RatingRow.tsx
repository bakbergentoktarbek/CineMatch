import { genreList } from '../lib/localization';
import { Link } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { api } from '../lib/api';
import { usePersonalInvalidation, useRateMovie } from '../lib/hooks';
import { MoviePoster, titleOnly } from './Movies';
import { RatingStars, useToast } from './UI';
import type { Rate } from '../lib/types';

export function RatingRow({ item }: { item: Rate }) { const movie = useQuery({ queryKey: ['movie', item.movie_id], queryFn: () => api.movie(item.movie_id) }); const rate = useRateMovie(item.movie_id); const invalidate = usePersonalInvalidation(); const toast = useToast(); const remove = useMutation({ mutationFn: () => api.deleteRating(item.movie_id), onSuccess: async () => { await invalidate(); toast('Баға жойылды'); }, onError: error => toast(error.message, 'error') }); return <article className="rating-row">{movie.data && <Link to={`/movies/${item.movie_id}`} className="tiny-poster"><MoviePoster movie={movie.data} /></Link>}<div className="rating-row-title"><Link to={`/movies/${item.movie_id}`}>{movie.data ? titleOnly(movie.data) : `Фильм #${item.movie_id}`}</Link><span className="muted small">{genreList(movie.data?.genres.slice(0, 2) ?? [], ' · ')}</span>{movie.isError && <span className="form-error small">{movie.error.message}</span>}</div><RatingStars value={item.rating} onChange={value => rate.mutate(value)} disabled={rate.isPending || remove.isPending} label="Баға" /><button className="icon-button" aria-label={`${item.movie_id} фильмінің бағасын жою`} disabled={remove.isPending} onClick={() => remove.mutate()}><Trash2 size={17} /></button></article>; }
