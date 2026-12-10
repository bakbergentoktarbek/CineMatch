import { describe, expect, it } from 'vitest';
import { genreLabel, genreList, hasPendingMetadata, overviewLabel } from '../lib/localization';
import { titleOnly } from '../components/Movies';

describe('TMDB presentation', () => {
  it('labels Kazakh and fallback descriptions honestly', () => {
    expect(overviewLabel('kk-KZ')).toBe('Сипаттама · Қазақша');
    expect(overviewLabel('ru-RU')).toContain('орыс тілінде');
    expect(overviewLabel('en-US')).toContain('ағылшын тілінде');
    expect(overviewLabel(null)).toContain('Бастапқы тілде');
  });
  it('prefers translated titles and preserves the MovieLens fallback', () => {
    expect(titleOnly({title:'Original (1995)', title_ru:'Русское название'})).toBe('Русское название');
    expect(titleOnly({title:'Original (1995)', title_en:'English title'})).toBe('English title');
    expect(titleOnly({title:'Original (1995)'})).toBe('Original');
  });
  it('translates visible genres without changing internal values', () => {
    const codes=['Action','Sci-Fi'];
    expect(genreList(codes)).toBe('Экшн / Ғылыми фантастика');
    expect(codes).toEqual(['Action','Sci-Fi']);
    expect(genreLabel('Unknown')).toBe('Unknown');
  });
  it('polls only queued metadata, including nested recommendations', () => {
    expect(hasPendingMetadata({items:[{movie:{tmdb_status:'pending'}}]})).toBe(true);
    expect(hasPendingMetadata({items:[{movie:{tmdb_status:'loaded'}}]})).toBe(false);
    expect(hasPendingMetadata({items:[{movie:{tmdb_status:null}}]})).toBe(false);
  });
});
