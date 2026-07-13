import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: false,
    proxy: {
      "/msme": "http://localhost:8000",
      "/portfolio": "http://localhost:8000",
      "/governance": "http://localhost:8000",
      "/audit": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
