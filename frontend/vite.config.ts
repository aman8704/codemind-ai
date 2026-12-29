import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      strictPort: true,
      // The browser calls /api on the same origin; Vite forwards it to FastAPI.
      proxy: { "/api": env.API_PROXY_TARGET || "http://127.0.0.1:8010" },
    },
  };
});
