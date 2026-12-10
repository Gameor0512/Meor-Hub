import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const apiTarget = process.env.API_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
    // En Docker sobre Windows los cambios de archivos no llegan por eventos.
    // Sondeo moderado: cada 300 ms consumía ~90 % de un núcleo sin hacer nada.
    watch: process.env.VITE_USE_POLLING
      ? { usePolling: true, interval: 1000, binaryInterval: 5000, ignored: ["**/node_modules/**", "**/dist/**", "**/public/**"] }
      : undefined,
  },
});
