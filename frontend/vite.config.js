import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // Let VS Code port forwarding / Microsoft dev tunnels (https://xxx-5173.<region>.devtunnels.ms)
    // reach the dev server. Vite blocks unknown hostnames otherwise ("Blocked request").
    allowedHosts: [".devtunnels.ms"],
    proxy: {
      // Every /api/... request from the browser is forwarded to FastAPI.
      // The browser only ever talks to one address, so we need no CORS setup.
      // 127.0.0.1 (not "localhost"): on Windows, localhost can resolve to IPv6 ::1,
      // where uvicorn is not listening.
      "/api": "http://127.0.0.1:8000",
    },
  },
});
