import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

// En développement, /api est relayé vers l'API FastAPI (port 8000), WebSocket compris.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.API_URL ?? "http://localhost:8000",
        changeOrigin: true,
        ws: true,
        rewrite: (chemin) => chemin.replace(/^\/api/, ""),
      },
    },
  },
});
