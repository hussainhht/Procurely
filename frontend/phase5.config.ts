import { defineConfig } from "@playwright/test";
const continuation = process.env.PROCURELY_SESSION === "phase51";
if (!continuation && process.env.PROCURELY_SESSION !== "phase5")
  throw Error("Explicit session required");
export default defineConfig({
  testDir: "phase5",
  testMatch: continuation ? "**/continuation.spec.ts" : "**/controlled.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 1200000,
  use: {
    baseURL: "http://127.0.0.1:5185",
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  webServer: [
    {
      command:
        '".venv/Scripts/python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 5187 --no-access-log',
      cwd: "..",
      env: { ENABLE_LIVE_LLM: "true" },
      url: "http://127.0.0.1:5187/api/models",
    },
    {
      command:
        "npm run preview -- --host 127.0.0.1 --port 5185 --strictPort --bypass-lock",
      env: { PROCURELY_TEST_PROXY: "phase51" },
      url: "http://127.0.0.1:5185",
    },
  ],
});
