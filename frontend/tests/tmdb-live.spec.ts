import { test, expect } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';

test('live TMDB metadata, images, Russian search and attribution', async ({ page, request }) => {
  const statusResponse = await request.get('http://127.0.0.1:8000/api/tmdb/status').catch(() => null);
  if (!statusResponse?.ok()) {
    test.skip(true, 'Local Backend is required for optional live verification');
    return;
  }
  const status = await statusResponse.json();
  test.skip(!status.configured || !status.cached_movies, 'Live TMDB token and preloaded metadata are required');
  await mkdir('../reports/kk-live-screenshots', { recursive: true });
  const response = await request.get('http://127.0.0.1:8000/api/movies/popular?limit=20');
  expect(response.ok()).toBe(true);
  const data = await response.json();
  const movie = data.items.find((m: { title_ru: string | null; poster_url: string | null; backdrop_url: string | null }) => m.title_ru && m.poster_url && m.backdrop_url);
  expect(movie).toBeTruthy();
  // A separate live check depends on the external CDN. Never disable TLS;
  // leave application/layout assertions strict when the CDN is reachable.
  const cdn = await request.get(movie.poster_url, {timeout:8000}).catch(() => null);
  if (!cdn || cdn.status()===429 || cdn.status()>=500) {
    await writeFile('../reports/kk_live_verification.json',JSON.stringify({verified:false,reason:'TMDB image CDN unavailable or TLS/network failure',interface_locale:'kk'},null,2));
    test.skip(true,'TMDB CDN is unavailable; cached/offline application is tested separately');
    return;
  }
  expect(cdn.ok()).toBe(true);
  const errors: string[]=[]; page.on('pageerror', error => errors.push(error.message));
  const imageNetworkErrors: string[]=[];
  page.on('requestfailed', req => {
    const reason=req.failure()?.errorText;
    if (req.url().startsWith('https://image.tmdb.org/') && reason && reason!=='net::ERR_ABORTED') imageNetworkErrors.push(reason);
  });
  const imageCheck = async (selector: string) => {
    const image = page.locator(`${selector}:is(img)`).first();
    try {
      await expect(image).toBeVisible();
      await image.scrollIntoViewIfNeeded();
      await expect.poll(() => image.evaluate((node: HTMLImageElement) => node.complete && node.naturalWidth > 0)).toBe(true);
      expect(await image.getAttribute('src')).toMatch(/^https:\/\/image\.tmdb\.org\//);
    } catch (error) {
      if (imageNetworkErrors.length) {
        await writeFile('../reports/kk_live_verification.json',JSON.stringify({verified:false,reason:'Browser cannot reach TMDB image CDN',network_errors:imageNetworkErrors,interface_locale:'kk'},null,2));
        test.skip(true,'Browser reported external TMDB image transport/TLS errors; offline UI remains tested');
      }
      throw error;
    }
  };
  for (const width of [1440,390]) {
    await page.setViewportSize({width,height:width===390?844:900});
    await page.goto('http://127.0.0.1:5173/');
    await expect(page.locator('html')).toHaveAttribute('lang','kk');
    await imageCheck('.hero-backdrop'); await imageCheck('.movie-card .movie-poster img');
    await expect(page.locator('.hero h1')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.evaluate(() => window.scrollTo(0,0));
    await page.screenshot({path:`../reports/kk-live-screenshots/home-${width}.png`,fullPage:true});
    await page.goto('http://127.0.0.1:5173/discover');
    await imageCheck('.movie-card img');
    await page.screenshot({path:`../reports/kk-live-screenshots/discover-${width}.png`,fullPage:true});
    await page.getByLabel('Фильмдерді іздеу',{exact:true}).fill(movie.title_ru);
    await page.getByRole('button',{name:'Іздеу',exact:true}).click();
    await expect(page.locator('.movie-title').first()).toContainText(movie.title_ru);
    await page.goto(`http://127.0.0.1:5173/movies/${movie.movie_id}`);
    await expect(page.locator('.details-copy h1')).toHaveText(movie.title_ru);
    await expect(page.locator('.overview-language')).toContainText(/Сипаттама/);
    await imageCheck('.details-backdrop'); await imageCheck('.details-main > .movie-poster img');
    expect(await page.locator('.movie-facts').evaluate(node => Array.from(node.querySelectorAll('dt')).every(dt => {
      const label = document.createRange(); label.selectNodeContents(dt);
      return label.getBoundingClientRect().right <= dt.nextElementSibling!.getBoundingClientRect().left;
    }))).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({path:`../reports/kk-live-screenshots/movie-details-${width}.png`,fullPage:true});
  }
  await page.goto('http://127.0.0.1:5173/about');
  await expect(page.getByText('This product uses the TMDB API but is not endorsed or certified by TMDB.')).toBeVisible();
  await expect(page.locator('.tmdb-attribution img')).toBeVisible();
  expect(await page.locator('.tmdb-attribution img').evaluate((node: HTMLImageElement) => node.naturalWidth>0)).toBe(true);
  expect(errors).toEqual([]);
  await writeFile('../reports/kk_live_verification.json',JSON.stringify({verified:true,interface_locale:'kk',movie_id:movie.movie_id,tmdb_id:movie.tmdb_id,title_ru:movie.title_ru,poster_loaded:true,backdrop_loaded:true,russian_search:true,widths:[1440,390],page_errors:errors},null,2));
});
