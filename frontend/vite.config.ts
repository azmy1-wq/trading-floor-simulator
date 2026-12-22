import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    // File events do not cross into Docker on Windows and macOS.
    watch: { usePolling: process.env.WATCH_POLLING === "true" },
    proxy: {
      "/api": { target: process.env.API_PROXY_TARGET ?? "http://localhost:8000", ws: true },
    },
  },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/test-setup.ts" },
});
