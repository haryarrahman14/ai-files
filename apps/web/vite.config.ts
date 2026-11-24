import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import { defineConfig } from "vite-plus";

export default defineConfig({
  server: { port: 3007, strictPort: true },
  resolve: { tsconfigPaths: true },
  // react's plugin must come after start's plugin
  plugins: [tailwindcss(), tanstackStart(), viteReact()],
  // the router plugin regenerates this file on every build, unformatted
  fmt: { ignorePatterns: ["src/routeTree.gen.ts"] },
  test: { environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"] },
});
