import { genreList } from '../lib/localization';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { usePersonal } from '../lib/hooks';
import { HeroBanner, MovieCarousel } from '../components/Movies';
import { ErrorState, Skeleton } from '../components/UI';

export default function Home() {
  const { user } = useAuth(); const profile = usePersonal(); const model = profile.data?.selected_model ?? 'xgboost';
  const popular = useQuery({ queryKey: ['movies', 'popular'], queryFn: api.popular });
  const high = useQuery({ queryKey: ['movies', 'high'], queryFn: () => api.movies({ sort: 'rating', page_size: 12 }) });
  const recommendations = useQuery({ queryKey: ['recommendations', user?.id, model, 'home'], queryFn: () => api.recommend(model), enabled: !!user });
  const genres = profile.data?.preferred_genres ?? [];
  const favorites = useQuery({ queryKey: ['movies', 'genres', genres], queryFn: () => api.movies({ genres, sort: 'popularity', page_size: 12 }), enabled: !!genres.length });
  const recent = useQuery({ queryKey: ['ratings', user?.id, 'home'], queryFn: () => api.ratings(), enabled: !!user });
  const recentMovies = useQuery({ queryKey: ['rated-movies', user?.id, recent.data?.items], queryFn: () => Promise.all((recent.data?.items ?? []).slice(0, 8).map(row => api.movie(row.movie_id))), enabled: !!recent.data?.items.length });
  const hero = recommendations.data?.items[0]?.movie ?? popular.data?.items[0];
  return <><div className="container">{popular.isPending ? <div className="hero-loading skeleton" aria-label="Фильм жүктелуде" /> : popular.isError ? <ErrorState error={popular.error} retry={() => void popular.refetch()} /> : hero && <HeroBanner movie={hero} prediction={recommendations.data?.items[0]} />}
    {!user && <section className="personal-invite"><div><span className="eyebrow">ӘРКІМНІҢ ӨЗ КИНОСЫ БАР</span><h2>Іздеу аз болсын.<br />Өзіңізге сай фильмдер көп болсын.</h2></div><div><p>Таныс фильмдерді бағалаңыз — CineMatch келесілерін талғамыңызға сай ұсынады.</p><Link className="button primary" to="/register">Талғамымды баптау</Link><span className="muted small">Алғашқы ұсынымдар — бес бағадан кейін.</span></div></section>}
    {user && recommendations.isError && <ErrorState error={recommendations.error} retry={() => void recommendations.refetch()} />}
    {recommendations.data && <MovieCarousel title="Сіз үшін арнайы" eyebrow="ТАЛҒАМЫҢЫЗ — БАСТЫ СЫНШЫ" movies={recommendations.data.items.map(p => p.movie)} predictions={recommendations.data.items} more="/for-you" />}
    <MovieCarousel title="Қайта оралып көретін фильмдер" eyebrow="MOVIELENS-ТЕГІ ТАНЫМАЛ ФИЛЬМДЕР" movies={popular.data?.items ?? []} more="/discover?sort=popularity" />
    {high.isError ? <ErrorState error={high.error} retry={() => void high.refetch()} /> : high.isPending ? <Skeleton /> : <MovieCarousel title="Жоғары бағалар. Үлкен хикаялар." movies={high.data.items} more="/discover?sort=rating" />}
    {favorites.data && <MovieCarousel title="Талғамыңызға жақын" eyebrow={genreList(genres)} movies={favorites.data.items} more={`/discover?${genres.map(g => `genres=${encodeURIComponent(g)}`).join('&')}`} />}
    {recentMovies.data && <MovieCarousel title="Жақында бағалаған фильмдеріңіз" movies={recentMovies.data} more="/collection?tab=rated" />}
    <section className="lab-invite"><div><span className="eyebrow">ҰСЫНЫМДАРДЫҢ АР ЖАҒЫНДА</span><h2>Мұнда тек<br />түйсік қана жұмыс істемейді.</h2><p>Алты әдіс, ашық метрикалар және екі түрлі талғам. CineMatch кино таңдауды қалай үйренетінін көріңіз.</p><Link className="text-link" to="/lab">ML Lab-пен танысу</Link></div><div className="lab-mark" aria-hidden="true"><span>СІЗДІҢ<br />ТАЛҒАМ.</span><span>БІЗДІҢ<br />ҒЫЛЫМ.</span></div></section>
  </div></>;
}
