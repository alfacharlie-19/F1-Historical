import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// base "./" so the build works under a GitHub Pages project path (/<repo>/).
export default defineConfig({
  base: "./",
  plugins: [svelte()],
});
