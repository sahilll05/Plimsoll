import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const repoBase = process.env.VITE_BASE_PATH ?? "/";

export default defineConfig({
  base: repoBase,
  plugins: [react(), tailwindcss()],
  server: {
    fs: {
      allow: [".."],
    },
  },
  worker: {
    format: "es",
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
});
