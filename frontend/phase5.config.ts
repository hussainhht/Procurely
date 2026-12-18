import { defineConfig } from "@playwright/test";
if (process.env.PROCURELY_SESSION !== "phase5")
  throw Error("Explicit session required");
export default defineConfig({
  testDir: "phase5",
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
        '".venv/Scripts/python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log',
      cwd: "..",
      env: { ENABLE_LIVE_LLM: "true" },
      url: "http://127.0.0.1:8000/api/models",
    },
    {
      command: "npm run preview -- --host 127.0.0.1 --port 5185 --strictPort",
      url: "http://127.0.0.1:5185",
    },
  ],
});
