import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 12000 },
  use: {
    baseURL: "http://127.0.0.1:5184",
    viewport: { width: 1440, height: 900 },
  },
  webServer: [
    {
      command:
        '".venv/Scripts/python.exe" -m uvicorn frontend.demo:app --host 127.0.0.1 --port 8000',
      cwd: "..",
      env: { ENABLE_LIVE_LLM: "false" },
      url: "http://127.0.0.1:8000/api/models",
    },
    {
      command: "npm run dev -- --port 5184 --strictPort",
      url: "http://127.0.0.1:5184",
    },
  ],
});
