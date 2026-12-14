import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    // Docker/Windows bind-mount üzerinde dosya değişiklikleri bazen
    // izlenemiyor; bu durumda Vite eski derlenmiş kodu sunar.
    // Anketleme (polling) her zaman güncel dosyayı okur.
    watch: {
      usePolling: true,
      interval: 300,
    },
    proxy: {
      "/api": {
        target: "http://backend:8000",
        changeOrigin: true,
      },
    },
  },
});
