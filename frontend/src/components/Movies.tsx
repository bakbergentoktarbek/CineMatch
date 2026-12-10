import { genreLabel, genreList, overviewLabel } from '../lib/localization';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bookmark, Check, Film, Heart, Star } from 'lucide-react';
import { motion, useReducedMotion } from 'framer-motion';
import type { Movie, Prediction } from '../lib/types';
import { useAuth } from '../lib/auth';
import { useCollectionToggle } from '../lib/hooks';

export const titleOnly = (movie: Pick<Movie, 'title'> & Partial<Pick<Movie, 'title_ru' | 'title_en'>>) => (movie.title_ru || movie.title_en || movie.title).replace(/\s*\(\d{4}\)\s*$/, '');
export const predictionLabel = (prediction: Pick<Prediction, 'used_method' | 'cold_start'>) => prediction.used_method === 'popularity' || prediction.cold_start ? 'Базалық баға' : prediction.used_method === 'content' ? 'Эвристикалық баға' : 'Сізге арналған болжам';
export function MovieOverview({ movie, className = 'overview' }: { movie: Movie; className?: string }) {
  if (!movie.overview) return null;
  return <div className={className}><span className="overview-language">{overviewLabel(movie.overview_language)}</span><p lang={movie.overview_language?.split('-')[0]}>{movie.overview}</p></div>;
}
export function MoviePoster({ movie, hero = false }: { movie: Movie; hero?: boolean }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  return <div className={`movie-poster ${hero ? 'hero-poster' : ''}`}>
    {movie.poster_url && failedUrl !== movie.poster_url ? <img src={movie.poster_url} alt={`«${titleOnly(movie)}» постері`} loading={hero ? 'eager' : 'lazy'} onError={() => setFailedUrl(movie.poster_url)} /> : <div className="poster-placeholder" role="img" aria-label={`Постер жоқ: ${titleOnly(movie)}`}><div className="poster-top"><span>CINEMATCH</span><Film size={16} strokeWidth={1} /></div><div className="poster-lines" aria-hidden="true" /><div className="poster-title">{titleOnly(movie)}</div><div className="poster-bottom"><span>{movie.release_year ?? 'Кино'}</span><span>{genreLabel(movie.genres[0] ?? "")}</span></div></div>}
  </div>;
}
export function MovieBackdrop({ movie, className = '' }: { movie: Movie; className?: string }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  return movie.backdrop_url && failedUrl !== movie.backdrop_url
    ? <img className={`movie-backdrop ${className}`} src={movie.backdrop_url} alt="" aria-hidden="true" loading="lazy" onError={() => setFailedUrl(movie.backdrop_url)} />
    : <div className={`movie-backdrop backdrop-placeholder ${className}`} aria-hidden="true" />;
}
export function MovieActions({ movie, large = false }: { movie: Movie; large?: boolean }) {
  const { user } = useAuth(); const navigate = useNavigate(); const favorite = useCollectionToggle('favorites', movie.movie_id); const watch = useCollectionToggle('watchlist', movie.movie_id);
  const click = (action: () => void) => user ? action() : navigate('/login', { state: { from: `/movies/${movie.movie_id}` } });
  return <div className={`movie-actions ${large ? 'large-actions' : ''}`}><button className={large ? 'button secondary' : 'icon-button'} aria-label={favorite.selected ? 'Таңдаулыдан алып тастау' : 'Таңдаулыға қосу'} aria-pressed={favorite.selected} disabled={!!user && favorite.loading} onClick={() => click(() => favorite.toggle())}><Heart size={18} fill={favorite.selected ? 'currentColor' : 'none'} />{large && (favorite.selected ? 'Таңдаулыда' : 'Таңдаулыға қосу')}</button><button className={large ? 'button secondary' : 'icon-button'} aria-label={watch.selected ? 'Көру тізімінен алып тастау' : 'Көру тізіміне қосу'} aria-pressed={watch.selected} disabled={!!user && watch.loading} onClick={() => click(() => watch.toggle())}>{watch.selected ? <Check size={18} /> : <Bookmark size={18} />}{large && (watch.selected ? 'Көру тізімінде' : 'Көру тізіміне қосу')}</button></div>;
}
export function MovieCard({ movie, prediction }: { movie: Movie; prediction?: Prediction }) { return <article className="movie-card"><div className="card-cover"><Link to={`/movies/${movie.movie_id}`} aria-label={`Толығырақ: ${titleOnly(movie)}`}><MoviePoster movie={movie} /></Link><MovieActions movie={movie} /></div><div className="card-meta"><span>{movie.release_year ?? 'Жылы көрсетілмеген'}</span><span className="historical-star"><Star size={13} />Жалпы баға: {movie.historical_rating?.toFixed(1) ?? '—'}/5</span></div><Link className="movie-title" to={`/movies/${movie.movie_id}`}>{titleOnly(movie)}</Link><div className="card-genres">{genreList(movie.genres.slice(0, 2), ' · ')}</div>{prediction && <div className="personal-score">{predictionLabel(prediction)} <strong>{prediction.predicted_rating.toFixed(2)} <span>/ 5</span></strong></div>}</article>; }
export function MovieCarousel({ title, eyebrow, movies, predictions, more }: { title: string; eyebrow?: string; movies: Movie[]; predictions?: Prediction[]; more?: string }) { if (!movies.length) return null; return <section className="movie-section">{eyebrow && <div className="eyebrow">{eyebrow}</div>}<div className="section-heading"><h2>{title}</h2>{more && <Link className="text-link" to={more}>Барлығын көру</Link>}</div><div className="movie-rail">{movies.map(movie => <MovieCard key={movie.movie_id} movie={movie} prediction={predictions?.find(p => p.movie.movie_id === movie.movie_id)} />)}</div></section>; }
export function HeroBanner({ movie, prediction }: { movie: Movie; prediction?: Prediction }) { const reduced = useReducedMotion(); return <section className={`hero ${movie.backdrop_url ? 'has-backdrop' : ''}`}><MovieBackdrop movie={movie} className="hero-backdrop" /><motion.div className="hero-copy" initial={reduced ? false : { opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .4 }}><div className="eyebrow"><span className="red-rule" /> КЕЛЕСІ СҮЙІКТІ ФИЛЬМІҢІЗ</div><h1>{titleOnly(movie)}</h1><div className="hero-meta"><span>{movie.release_year}</span><span>{genreList(movie.genres.slice(0, 3))}</span></div><MovieOverview movie={movie} className="hero-description" /><div className="hero-ratings"><div><span className="muted">Жалпы баға · MovieLens</span><strong><Star size={19} />{movie.historical_rating?.toFixed(1) ?? '—'}<small>/ 5</small></strong></div>{prediction && <div><span className="muted">{predictionLabel(prediction)}</span><strong>{prediction.predicted_rating.toFixed(2)}<small>/ 5</small></strong></div>}</div><div className="hero-buttons"><Link className="button primary" to={`/movies/${movie.movie_id}`}>Фильм туралы толығырақ</Link><MovieActions movie={movie} large /></div><p className="hero-footnote">{movie.historical_rating_count.toLocaleString('kk-KZ')} тарихи баға · MovieLens</p></motion.div><div className="hero-art"><MoviePoster movie={movie} hero /><span className="hero-art-caption">Кино таңдаудан басталады.</span></div></section>; }
