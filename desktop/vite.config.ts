/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const contracts = fileURLToPath(
  new URL("../packages/api-contracts/src/index.ts", import.meta.url),
);

// The Tauri dev server port is fixed so that `tauri.conf.json` can point at
// it without a discovery step.
const DEV_SERVER_PORT = 1420;

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@atlas/api-contracts": contracts,
    },
  },
  server: {
    port: DEV_SERVER_PORT,
    strictPort: true,
  },
  build: {
    outDir: "dist",
    target: "es2022",
    sourcemap: false,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
