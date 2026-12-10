import { genreList } from '../lib/localization';
import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { Star } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { usePersonal, usePersonalInvalidation, useRateMovie } from '../lib/hooks';
import { MovieActions, MovieBackdrop, MovieOverview, MovieCarousel, MoviePoster, predictionLabel, titleOnly } from '../components/Movies';
import { EmptyState, ErrorState, RatingStars, Skeleton, useToast } from '../components/UI';

export default function MovieDetails() {
  const id = Number(useParams().id); const { user } = useAuth(); const profile = usePersonal(); const toast = useToast(); const invalidate = usePersonalInvalidation();
  const movie = useQuery({ queryKey: ['movie', id], queryFn: () => api.movie(id), enabled: Number.isInteger(id) && id > 0 });
  const similar = useQuery({ queryKey: ['similar', id], queryFn: () => api.similar(id), enabled: !!movie.data });
  const ownRating = profile.data?.ratings.find(r => r.movie_id === id)?.rating ?? null;
  const model = profile.data?.selected_model ?? 'xgboost';
  const prediction = useQuery({ queryKey: ['prediction', user?.id, id, model], queryFn: () => api.predict(id, model), enabled: !!user && profile.isSuccess && ownRating === null && !!movie.data, retry: false });
  const rate = useRateMovie(id);
  async function remove() { try { await api.deleteRating(id); await invalidate(); toast('Баға жойылды'); } catch (error) { toast(error instanceof Error ? error.message : 'Баға жойылмады', 'error'); } }
  if (!Number.isInteger(id) || id < 1) return <div className="container page"><EmptyState title="Фильм табылмады"><Link to="/discover">Каталогқа оралу</Link></EmptyState></div>;
  if (movie.isPending) return <div className="container page"><Skeleton count={3} /></div>;
  if (movie.isError) return <div className="container page"><ErrorState error={movie.error} retry={() => void movie.refetch()} /></div>;
  if (!movie.data) return null;
  const m = movie.data;
  return <div className="container page movie-details"><MovieBackdrop movie={m} className="details-backdrop" /><Link className="text-link" to="/discover">Фильмдер каталогы</Link><section className="details-main"><MoviePoster movie={m} /><div className="details-copy"><div className="eyebrow">{m.release_year ?? 'MOVIELENS'} / {genreList(m.genres)}</div><h1>{titleOnly(m)}</h1>{m.original_title && m.original_title !== titleOnly(m) && <p className="original-title">{m.original_title}</p>}<div className="details-ratings"><div><span className="muted">Жалпы баға · MovieLens</span><strong><Star size={20} />{m.historical_rating?.toFixed(2) ?? '—'}<small>/ 5</small></strong><span className="muted small">{m.historical_rating_count.toLocaleString('kk-KZ')} баға</span></div>{ownRating !== null ? <div><span className="muted">Сіздің бағаңыз</span><strong>{ownRating.toFixed(1)}<small>/ 5</small></strong></div> : prediction.data && <div><span className="muted">{predictionLabel(prediction.data)}</span><strong>{prediction.data.predicted_rating.toFixed(2)}<small>/ 5</small></strong></div>}</div>{prediction.isError && ownRating === null && <p className="notice">{prediction.error instanceof ApiError && prediction.error.status === 409 ? 'Бұл фильмге бағаңыз қойылған.' : prediction.error.message} <button className="text-button" onClick={() => void profile.refetch()}>Профильді жаңарту</button></p>}<MovieOverview movie={m} /><dl className="movie-facts">{m.release_date && <><dt>Премьерасы</dt><dd>{new Date(m.release_date + "T00:00:00").toLocaleDateString("kk-KZ")}</dd></>}{m.director && <><dt>Режиссері</dt><dd>{m.director}</dd></>}{m.runtime !== null && <><dt>Ұзақтығы</dt><dd>{m.runtime} мин.</dd></>}{m.cast?.length ? <><dt>Рөлдерде</dt><dd>{m.cast.join(', ')}</dd></> : null}</dl><MovieActions movie={m} large />{user ? <div className="rate-panel">{profile.isError ? <ErrorState error={profile.error} retry={() => void profile.refetch()} /> : <RatingStars value={ownRating} onChange={rating => rate.mutate(rating)} disabled={rate.isPending || profile.isPending} />}{ownRating !== null && <button className="text-button" onClick={() => void remove()}>Бағаны жою</button>}<p className="muted small">Әр баға профиліңізді нақтылайды. Жарты жұлдызды да таңдауға болады.</p></div> : <p className="notice"><Link to="/login" state={{ from: `/movies/${id}` }}>Кіріңіз</Link>, фильмді бағалап, жеке болжамды көру үшін.</p>}{prediction.data && ownRating === null && <p className="muted small">{prediction.data.explanation}</p>}</div></section>{similar.isPending ? <Skeleton count={4} /> : similar.isError ? <ErrorState error={similar.error} retry={() => void similar.refetch()} /> : <MovieCarousel title="Осы бағытта жалғастыру" eyebrow="ҰҚСАС ЖАНРЛАР МЕН ТЕГТЕР" movies={similar.data?.map(row => row.movie) ?? []} />}</div>;
}
