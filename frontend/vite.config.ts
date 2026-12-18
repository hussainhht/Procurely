import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
const proxy = {
  "/api":
    process.env.PROCURELY_TEST_PROXY === "mock"
      ? "http://127.0.0.1:5186"
      : process.env.PROCURELY_TEST_PROXY === "phase51"
        ? "http://127.0.0.1:5187"
        : "http://127.0.0.1:8000",
};
export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
});
