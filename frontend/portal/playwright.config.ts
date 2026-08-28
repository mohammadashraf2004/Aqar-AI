import { defineConfig } from "@playwright/test";

/**
 * Smoke E2E. Requires the backend API running (NEXT_PUBLIC_API_URL) and a seeded
 * developer login in E2E_EMAIL / E2E_PASS. CI runs this in its own job.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  use: { baseURL: "http://localhost:3001", trace: "on-first-retry" },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:3001",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
