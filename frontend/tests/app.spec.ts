import { test, expect } from '@playwright/test';
import { createHmac } from 'node:crypto';
import { mkdir } from 'node:fs/promises';
import { E2E_SECRET } from './constants';
test.beforeAll(async () => { await mkdir('../reports/kk-screenshots', { recursive: true }); });

test('real registration, cold start, five ratings, six models, collections and expiry', async ({ page }) => {
  const username = `viewer_${Date.now()}`;
  await page.goto('/register');
  await page.getByLabel('Пайдаланушы аты', { exact: true }).fill(username);
  await page.getByLabel('Электрондық пошта', { exact: true }).fill(`${username}@example.org`);
  await page.getByLabel('Құпиясөз', { exact: true }).fill('Cinema-e2e-password1');
  await page.getByRole('button', { name: 'Аккаунт ашу', exact: true }).click();
  await expect(page).toHaveURL(/onboarding/);
  await page.getByRole('button', { name: 'Экшн', exact: true }).click();
  await page.getByRole('button', { name: 'Триллер', exact: true }).click();
  await page.getByRole('button', { name: 'Жанрларды сақтап, жалғастыру' }).click();
  await page.getByRole('link', { name: 'Сізге арналған', exact: true }).click();
  await expect(page.getByText('Сүйікті жанрларыңыздан бастайық')).toBeVisible();
  await expect(page.getByText('Қолданылған модель: Танымалдық моделі', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Талғамды баптауды жалғастыру' }).click();
  await page.getByRole('button', { name: 'Жанрларды сақтап, жалғастыру' }).click();
  for (let index = 0; index < 5; index++) {
    await page.locator('.onboard-movie').nth(index).getByRole('radio').nth(7).click();
    await expect(page.getByTestId('rating-progress')).toHaveText(`${index + 1}/5`);
  }
  await page.getByRole('link', { name: 'Жеке ML ұсынымдарымды көрсету' }).click();
  await expect(page.getByText('Қолданылған модель: XGBoost', { exact: true })).toBeVisible();
  await expect(page.locator('.recommendations-grid .movie-card')).toHaveCount(20);
  await page.screenshot({ path: '../reports/kk-screenshots/for-you-1440.png', fullPage: true });
  for (const model of ['mlp', 'linear', 'ridge', 'content', 'popularity', 'xgboost']) {
    await page.getByLabel('Ұсыным моделі').selectOption(model);
    await expect(page.locator('.recommendations-grid .movie-card')).toHaveCount(20);
    const label = model === 'content' ? 'Контенттік сүзгілеу' : model === 'popularity' ? 'Танымалдық моделі' : model === 'linear' ? 'Сызықтық регрессия' : model === 'ridge' ? 'Ridge регрессиясы' : model === 'mlp' ? 'MLP' : 'XGBoost';
    await expect(page.getByText(`Қолданылған модель: ${label}`, { exact: true })).toBeVisible();
  }
  await page.locator('.recommendations-grid .movie-title').first().click();
  await expect(page.locator('.details-copy h1')).toBeVisible();
  await page.locator('.details-copy').getByRole('button', { name: 'Таңдаулыға қосу', exact: true }).click();
  await expect(page.locator('.details-copy').getByRole('button', { name: 'Таңдаулыдан алып тастау' })).toHaveAttribute('aria-pressed', 'true');
  await page.locator('.details-copy').getByRole('button', { name: 'Көру тізіміне қосу', exact: true }).click();
  await expect(page.locator('.details-copy').getByRole('button', { name: 'Көру тізімінен алып тастау' })).toHaveAttribute('aria-pressed', 'true');
  await page.screenshot({ path: '../reports/kk-screenshots/movie-details-1440.png', fullPage: true });
  await page.getByRole('link', { name: 'Менің жинағым', exact: true }).click();
  await expect(page.locator('.movie-grid .movie-card')).toHaveCount(1);
  await page.getByRole('button', { name: 'Көргім келеді', exact: true }).click();
  await expect(page.locator('.movie-grid .movie-card')).toHaveCount(1);
  await page.getByRole('button', { name: 'Бағаланған фильмдер', exact: true }).click();
  await expect(page.locator('.rating-row')).toHaveCount(5);
  await page.locator('.rating-row').first().getByRole('radio', { name: 'Баға: 2.5', exact: true }).click();
  await expect(page.locator('.rating-row').first().getByRole('radio', { name: 'Баға: 2.5', exact: true })).toBeChecked();
  await page.locator('.rating-row').first().locator('.rating-row-title a').click();
  await expect(page.locator('.details-copy').getByRole('radio', { name: 'Сіздің бағаңыз: 2.5', exact: true })).toBeChecked();
  await page.getByRole('link', { name: 'Менің жинағым', exact: true }).click();
  await page.getByRole('button', { name: 'Бағаланған фильмдер', exact: true }).click();
  await page.locator('.rating-row').first().getByRole('button', { name: /фильмінің бағасын жою$/ }).click();
  await expect(page.locator('.rating-row')).toHaveCount(4);
  await page.getByRole('link', { name: 'Сізге арналған', exact: true }).click();
  await expect(page.getByText('Сүйікті жанрларыңыздан бастайық')).toBeVisible();
  await page.getByRole('link', { name: 'Менің профилім', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Талғам баптаулары', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Драма', exact: true }).click();
  await page.getByLabel('Ұсыным моделі').selectOption('ridge');
  await page.getByRole('button', { name: 'Талғам баптауларын сақтау', exact: true }).click();
  await expect(page.getByText('Талғам баптаулары сақталды', { exact: true })).toBeVisible();
  await page.screenshot({ path: '../reports/kk-screenshots/profile-1440.png', fullPage: true });
  await page.getByRole('link', { name: 'Сізге арналған', exact: true }).click();
  await expect(page.getByText('Сұралған модель: Ridge регрессиясы', { exact: true })).toBeVisible();
  // A real expired HS256 JWT signed only by the disposable test backend's key.
  const encode = (data: unknown) => Buffer.from(JSON.stringify(data)).toString('base64url');
  const prefix = `${encode({ alg: 'HS256', typ: 'JWT' })}.${encode({ sub: '1', iat: Math.floor(Date.now() / 1000) - 7200, exp: Math.floor(Date.now() / 1000) - 3600, iss: 'cinematch', aud: 'cinematch-api' })}`;
  const token = `${prefix}.${createHmac('sha256', E2E_SECRET).update(prefix).digest('base64url')}`;
  await page.evaluate(async value => { const source = '/src/lib/api.ts'; const module: typeof import('../src/lib/api') = await import(source); module.setAccessToken(value); await module.api.me().catch(() => undefined); }, token);
  await expect(page).toHaveURL(/login/);
  await expect(page.getByText('Сессия аяқталды. Қайта кіріңіз.', { exact: true })).toBeVisible();
  await page.getByLabel('Пайдаланушы аты немесе пошта').fill(username);
  await page.getByLabel('Құпиясөз', { exact: true }).fill('Cinema-e2e-password1');
  await page.getByRole('button', { name: 'Кіру', exact: true }).click();
  await expect(page).toHaveURL(/for-you/);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Мәзірді ашу', exact: true }).click();
  await page.getByRole('button', { name: 'Аккаунттан шығу', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Кіру', exact: true })).toBeVisible();
});

test('server-side discover, actual ML Lab and two-profile demo', async ({ page }) => {
  const errors: string[] = []; page.on('pageerror', error => errors.push(error.message));
  await page.goto('/discover');
  await page.getByLabel('Фильмдерді іздеу', { exact: true }).fill('Toy Story');
  await page.getByRole('button', { name: 'Іздеу', exact: true }).click();
  await expect(page.locator('.movie-title').first()).toContainText('Toy Story');
  await expect(page).toHaveURL(/q=Toy/);
  await page.getByRole('button', { name: 'Тазарту', exact: true }).click();
  await page.getByRole('button', { name: /^Жанрлар/ }).click();
  await page.getByRole('button', { name: 'Экшн', exact: true }).click();
  await page.getByLabel('Шыққан жылы').fill('1995');
  await page.getByLabel('Шыққан жылы').press('Enter');
  await expect(page).toHaveURL(/year=1995/);
  await expect(page.locator('.movie-card').first()).toBeVisible();
  await page.goto('/lab');
  await expect(page.getByRole('heading', { name: 'ML Lab.' })).toBeVisible();
  await expect(page.locator('#models tbody tr')).toHaveCount(6);
  await expect(page.locator('.architecture > div')).toHaveCount(5);
  await expect(page.locator('#pca .recharts-scatter-symbol').first()).toBeAttached();
  await page.getByRole('link', { name: 'Екі кино талғамын салыстыру' }).click();
  await expect(page.locator('.demo-editor')).toHaveCount(2);
  await page.getByRole('button', { name: 'Профильдерді салыстыру', exact: true }).click();
  await expect(page.locator('.demo-output')).toBeVisible();
  await expect(page.locator('.demo-results')).toHaveCount(2);
  await expect(page.locator('.demo-ranking li')).toHaveCount(20);
  await page.locator('.demo-results').first().getByRole('button', { name: 'Қарапайым сүзгі', exact: true }).click();
  await expect(page.locator('.demo-results').first().locator('.demo-ranking li')).toHaveCount(10);
  expect(errors).toEqual([]);
});

test('responsive layouts and screenshots at all requested sizes', async ({ page }) => {
  await mkdir('../reports/kk-screenshots', { recursive: true });
  for (const [width, height] of [[1920, 1080], [1440, 900], [768, 1024], [390, 844]]) {
    await page.setViewportSize({ width, height }); await page.goto('/');
    await expect(page.locator('.hero h1')).toBeVisible();
    await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.hero-copy')!).opacity) >= .99);
    await page.screenshot({ path: `../reports/kk-screenshots/home-${width}.png`, fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    if (width < 950) { await page.getByRole('button', { name: 'Мәзірді ашу' }).click(); await expect(page.getByRole('link', { name: 'Каталог', exact: true }).first()).toBeVisible(); await page.getByRole('button', { name: 'Мәзірді жабу' }).click(); }
    for (const [route, name] of [['/discover', 'discover'], ['/lab', 'lab'], ['/lab/demo', 'demo']]) {
      await page.goto(route); await expect(page.locator('h1')).toBeVisible();
      if (route === '/discover') await expect(page.locator('.movie-card')).toHaveCount(24);
      if (route === '/lab') await expect(page.locator('#models tbody tr')).toHaveCount(6);
      if (route === '/lab/demo') { await page.getByRole('button', { name: 'Профильдерді салыстыру', exact: true }).click(); await expect(page.locator('.demo-output')).toBeVisible(); }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
      await page.screenshot({ path: `../reports/kk-screenshots/${name}-${width}.png`, fullPage: true });
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const [route, name] of [['/discover', 'discover'], ['/lab', 'lab'], ['/lab/demo', 'demo']]) {
    await page.goto(route); await expect(page.locator('h1')).toBeVisible();
    if (route === '/lab') await expect(page.locator('#models tbody tr')).toHaveCount(6);
    if (route === '/lab/demo') { await page.getByRole('button', { name: 'Профильдерді салыстыру', exact: true }).click(); await expect(page.locator('.demo-output')).toBeVisible(); }
    await page.screenshot({ path: `../reports/kk-screenshots/${name}-1440.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ['/discover', '/lab', '/lab/demo', '/login']) {
    await page.goto(route); await expect(page.locator('h1')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }
});
