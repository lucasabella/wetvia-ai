import tailwindcss from "@tailwindcss/vite";
import { sveltekit } from "@sveltejs/kit/vite";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [tailwindcss(), sveltekit()],
  resolve: { dedupe: ["svelte"] },
  define: {
    "import.meta.env.VITE_KAMERCHAT_API_BASE": JSON.stringify(
      process.env.VITE_KAMERCHAT_API_BASE || "demo",
    ),
  },
  server: {
    proxy:
      process.env.VITE_LOCAL_CHAT === "true"
        ? { "/api/chat": "http://127.0.0.1:8008" }
        : undefined,
  },
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
  },
});
