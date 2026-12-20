import { defineConfig, devices } from '@playwright/test'

// Needs BOTH servers running: backend (uvicorn, AUTH_MODE=dev) and `npm run dev`.
export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://localhost:5173' },
  projects: [{ name: 'desktop', use: { ...devices['Desktop Chrome'] } }, { name: 'mobile', use: { ...devices['Pixel 7'] } }],
})
