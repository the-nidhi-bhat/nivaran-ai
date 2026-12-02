import { defineConfig } from "@playwright/test";

const frontendBaseURL = process.env.FRONTEND_URL || "http://localhost:3002";
const backendBaseURL = process.env.BACKEND_URL || "http://127.0.0.1:8002";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? undefined : 1,
  reporter: "html",
  use: {
    baseURL: frontendBaseURL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    actionTimeout: 15000,
    navigationTimeout: 30000,
  },
  webServer: {
    command: "npm.cmd run dev -- --port 3002",
    url: frontendBaseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 120 * 1000,
  },
  // Expose backend URL to tests via env
  // Tests read process.env.BACKEND_URL directly
});
