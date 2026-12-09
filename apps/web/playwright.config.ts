import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir:"./tests", testMatch:"**/*.spec.ts", timeout:45000,
  use:{baseURL:process.env.FALSIFY_WEB_URL ?? "http://localhost:3000", ...devices["Desktop Chrome"]},
});
