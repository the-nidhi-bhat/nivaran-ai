import { defineConfig } from "@playwright/test";
import * as os from "os";
import * as path from "path";

const frontendBaseURL = new URL(process.env.FRONTEND_URL || "http://localhost:3002");
const backendBaseURL = new URL(process.env.BACKEND_URL || "http://127.0.0.1:8002");
const repoRoot = path.resolve(__dirname, "..");
const qaDbPath = process.env.NIVARAN_DB_PATH || path.join(os.tmpdir(), "nivaran-qa-playwright.sqlite3");
const adminKey = process.env.NIVARAN_DEMO_ADMIN_KEY || "test-key-not-for-production";
const corsOrigins = [
  frontendBaseURL.origin,
  `http://127.0.0.1:${frontendBaseURL.port}`,
  `http://localhost:${frontendBaseURL.port}`,
  "http://localhost:3000",
  "http://127.0.0.1:3000",
].filter((v, i, a) => a.indexOf(v) === i).join(",");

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
process.env.NIVARAN_DEMO_ADMIN_KEY = adminKey;

const py = process.env.PYTHON || "python";
const backendCmd = `${py} -c "import os; p=r'${qaDbPath.replace(/\\/g, "\\\\")}'; os.path.exists(p) and os.remove(p)" && ${py} -m uvicorn app.main:app --host ${backendBaseURL.hostname} --port ${backendBaseURL.port}`;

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
  webServer: [
    {
      command: backendCmd,
      url: `${backendBaseURL.origin}/health`,
      cwd: repoRoot,
      env: {
        PYTHONPATH: "backend",
        NIVARAN_DB_PATH: qaDbPath,
        NIVARAN_DEMO_ADMIN_KEY: adminKey,
        NIVARAN_CORS_ORIGINS: corsOrigins,
        HF_HUB_OFFLINE: "1",
      },
      reuseExistingServer: false,
      timeout: 120 * 1000,
    },
    {
      command: `npm run dev -- --hostname ${frontendBaseURL.hostname} --port ${frontendBaseURL.port}`,
      url: frontendBaseURL.origin,
      cwd: path.resolve(__dirname),
      env: { NEXT_PUBLIC_NIVARAN_API_BASE: backendBaseURL.origin },
      reuseExistingServer: false,
      timeout: 120 * 1000,
    },
  ],
});
