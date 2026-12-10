const GENRES: Record<string, string> = {
  Action: 'Экшн', Adventure: 'Шытырман оқиға', Animation: 'Анимация', Children: 'Балаларға арналған',
  Comedy: 'Комедия', Crime: 'Қылмыс', Documentary: 'Деректі фильм', Drama: 'Драма',
  Fantasy: 'Фэнтези', 'Film-Noir': 'Нуар', Horror: 'Қорқынышты фильм', Musical: 'Мюзикл',
  Mystery: 'Детектив', Romance: 'Мелодрама', 'Sci-Fi': 'Ғылыми фантастика', Thriller: 'Триллер',
  War: 'Соғыс', Western: 'Вестерн', '(no genres listed)': 'Жанры көрсетілмеген', IMAX: 'IMAX',
};
export const genreLabel = (genre: string) => GENRES[genre] ?? genre;
export const genreList = (genres: string[], separator = ' / ') => genres.map(genreLabel).join(separator);

export function overviewLabel(language?: string | null) {
  if (language?.startsWith('kk')) return 'Сипаттама · Қазақша';
  if (language?.startsWith('ru')) return 'Қазақша аудармасы жоқ · Сипаттама орыс тілінде';
  if (language?.startsWith('en')) return 'Қазақша аудармасы жоқ · Сипаттама ағылшын тілінде';
  return 'Сипаттама · Бастапқы тілде';
}

export function hasPendingMetadata(value: unknown, depth = 0): boolean {
  if (!value || typeof value !== 'object' || depth > 5) return false;
  if ('tmdb_status' in value && value.tmdb_status === 'pending') return true;
  return Object.values(value).some(item => hasPendingMetadata(item, depth + 1));
}
