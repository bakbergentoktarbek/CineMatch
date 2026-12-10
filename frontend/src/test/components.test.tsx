import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { GenreFilter, Modal, Pagination, RatingStars } from '../components/UI';
import { MovieBackdrop, MoviePoster, MovieOverview, predictionLabel } from '../components/Movies';
import type { Movie } from '../lib/types';

describe('reusable controls', () => {
  it('preserves a Russian overview with an explicit fallback label', () => {
    render(<MovieOverview movie={{overview:'Исходное описание',overview_language:'ru-RU'} as Movie} />);
    expect(screen.getByText('Исходное описание')).toHaveAttribute('lang','ru');
    expect(screen.getByText('Қазақша аудармасы жоқ · Сипаттама орыс тілінде')).toBeInTheDocument();
  });
  it('displays a genuine Kazakh overview as Kazakh', () => {
    render(<MovieOverview movie={{overview:'Қазақша мәтін',overview_language:'kk-KZ'} as Movie} />);
    expect(screen.getByText('Қазақша мәтін')).toHaveAttribute('lang','kk');
    expect(screen.getByText('Сипаттама · Қазақша')).toBeInTheDocument();
  });
  it('distinguishes baseline, content proxy and personalized forecast', () => { expect(predictionLabel({ used_method: 'popularity', cold_start: false })).toBe('Базалық баға'); expect(predictionLabel({ used_method: 'content', cold_start: false })).toBe('Эвристикалық баға'); expect(predictionLabel({ used_method: 'mlp', cold_start: false })).toBe('Сізге арналған болжам'); });
  it('supports an exact half-star rating and keyboard radios', () => { const change = vi.fn(); render(<RatingStars value={3} onChange={change} />); expect(screen.getAllByRole('radio')).toHaveLength(10); fireEvent.click(screen.getByRole('radio', { name: 'Сіздің бағаңыз: 4.5' })); expect(change).toHaveBeenCalledWith(4.5); });
  it('toggles genres without mutating saved preferences', () => { const selected = ['Action']; const change = vi.fn(); render(<GenreFilter genres={['Action', 'Drama']} selected={selected} onChange={change} />); fireEvent.click(screen.getByRole('button', { name: 'Драма' })); expect(change).toHaveBeenCalledWith(['Action', 'Drama']); expect(selected).toEqual(['Action']); });
  it('constrains pagination at both ends', () => { render(<Pagination page={1} size={24} total={24} onChange={vi.fn()} />); expect(screen.getByRole('button', { name: 'Алдыңғы бет' })).toBeDisabled(); expect(screen.getByRole('button', { name: 'Келесі бет' })).toBeDisabled(); });
  it('closes the dialog on Escape', () => { const close = vi.fn(); render(<Modal title="Поиск" onClose={close}><input aria-label="Запрос" /></Modal>); expect(screen.getByRole('dialog')).toBeInTheDocument(); fireEvent.keyDown(document, { key: 'Escape' }); expect(close).toHaveBeenCalledOnce(); });
  it('uses an honest poster placeholder instead of unrelated photos', () => { const movie = { title: 'Toy Story (1995)', release_year: 1995, genres: ['Animation'], poster_url: null } as Movie; const { container } = render(<MoviePoster movie={movie} />); expect(screen.getByRole('img', { name: 'Постер жоқ: Toy Story' })).toBeInTheDocument(); expect(container.querySelector('img')).toBeNull(); });
  it('falls back cleanly when a future TMDB backdrop fails to load', () => { const movie = { backdrop_url: 'https://images.example.invalid/backdrop.jpg' } as Movie; const { container } = render(<MovieBackdrop movie={movie} />); const image = container.querySelector('img')!; fireEvent.error(image); expect(container.querySelector('img')).toBeNull(); expect(container.querySelector('.backdrop-placeholder')).toBeInTheDocument(); });
});
