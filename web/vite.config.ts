import { defineConfig } from "vite";

const backendHttp = process.env.YIQI_BACKEND_HTTP_URL || "http://127.0.0.1:8000";
const backendWs = process.env.YIQI_BACKEND_WS_URL || "ws://127.0.0.1:8000";

export default defineConfig({
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/control": {
        target: backendHttp,
        changeOrigin: true,
      },
      "/ws": {
        target: backendWs,
        ws: true,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
