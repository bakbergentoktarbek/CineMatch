import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { E2E_SECRET } from './tests/constants';

const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const python = resolve('../.venv/Scripts/python.exe');
export default defineConfig({
  testDir: './tests', testMatch: '**/*.spec.ts', fullyParallel: false, workers: 1,
  timeout: 120000, expect: { timeout: 15000 }, reporter: [['list'], ['json', { outputFile: '../reports/frontend_e2e.json' }]],
  use: { baseURL: 'http://127.0.0.1:5174', viewport: { width: 1440, height: 900 }, headless: true,
    launchOptions: existsSync(chrome) ? { executablePath: chrome } : {}, screenshot: 'only-on-failure', trace: 'off' },
  webServer: [
    { command: `"${python}" tests/e2e_backend.py`, url: 'http://127.0.0.1:18000/api/health', timeout: 120000, reuseExistingServer: false,
      env: { CINEMATCH_JWT_SECRET: E2E_SECRET, OMP_NUM_THREADS: '4', OPENBLAS_NUM_THREADS: '4', MKL_NUM_THREADS: '4' } },
    { command: `"${process.execPath}" node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174 --strictPort`, url: 'http://127.0.0.1:5174', timeout: 60000, reuseExistingServer: false,
      env: { VITE_API_BASE_URL: 'http://127.0.0.1:18000' } },
  ],
});
