import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The pages and the API share one address, so the login cookie needs no extra rules.
const api = "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/sessions": api, "/auth": api, "/templates": api, "/docs": api, "/openapi.json": api } },
  build: { outDir: "../dist", emptyOutDir: true, assetsInlineLimit: 0 },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/test-setup.ts", css: true }, // css: one test reads the colours
});
