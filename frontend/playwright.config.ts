import { defineConfig } from "@playwright/test";
const python =
  process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python";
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
      command: `"${python}" -m uvicorn frontend.demo:app --host 127.0.0.1 --port 5186`,
      cwd: "..",
      env: { ENABLE_LIVE_LLM: "false" },
      url: "http://127.0.0.1:5186/api/models",
    },
    {
      command:
        "npm run preview -- --host 127.0.0.1 --port 5184 --strictPort --bypass-lock",
      env: { PROCURELY_TEST_PROXY: "mock" },
      url: "http://127.0.0.1:5184",
    },
  ],
});
