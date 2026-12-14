import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    // Playwright E2E specs (*.spec.ts under e2e/) are not Vitest tests.
    exclude: ["**/node_modules/**", "**/e2e/**"],
  },
});
