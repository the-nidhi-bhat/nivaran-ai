import { defineConfig } from "@playwright/test";

const frontendBaseURL = new URL(process.env.FRONTEND_URL || "http://localhost:3002");
const backendBaseURL = new URL(process.env.BACKEND_URL || "http://127.0.0.1:8002");
const serverMode = process.env.NIVARAN_QA_PRODUCTION === "1" ? "start" : "dev";

for (const url of [frontendBaseURL, backendBaseURL]) {
  if (url.protocol !== "http:" || !["localhost", "127.0.0.1"].includes(url.hostname) ||
      !url.port || ["3000", "8000"].includes(url.port)) {
    throw new Error("Playwright requires separate local QA ports. Configure BACKEND_URL with a disposable database.");
  }
}
if (frontendBaseURL.port === backendBaseURL.port) {
  throw new Error("Playwright frontend and backend ports must differ.");
}

process.env.BACKEND_URL = backendBaseURL.origin;

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  workers: process.env.CI ? undefined : 1,
  reporter: "html",
  use: {
    baseURL: frontendBaseURL.origin,
    trace: "off",
    screenshot: "off",
    actionTimeout: 15000,
    navigationTimeout: 30000,
  },
  webServer: {
    command: `npm run ${serverMode} -- --hostname ${frontendBaseURL.hostname} --port ${frontendBaseURL.port}`,
    url: frontendBaseURL.origin,
    env: { NEXT_PUBLIC_NIVARAN_API_BASE: backendBaseURL.origin },
    reuseExistingServer: false,
    timeout: 120 * 1000,
  },
});
