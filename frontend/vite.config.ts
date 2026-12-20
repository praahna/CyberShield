import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Optional trusted local HTTPS for mobile testing (e.g. mkcert).
// Never commits certs; leave env vars unset for normal HTTP dev.
const httpsCertPath = process.env.VITE_DEV_HTTPS_CERT;
const httpsKeyPath = process.env.VITE_DEV_HTTPS_KEY;
const devHttpsConfig =
  httpsCertPath &&
  httpsKeyPath &&
  fs.existsSync(path.resolve(httpsCertPath)) &&
  fs.existsSync(path.resolve(httpsKeyPath))
    ? {
        cert: fs.readFileSync(path.resolve(httpsCertPath)),
        key: fs.readFileSync(path.resolve(httpsKeyPath)),
      }
    : undefined;

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    https: devHttpsConfig,
    proxy: {
      '/api': {
        target: process.env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('chart.js') || id.includes('react-chartjs-2')) return 'vendor-charts';
            if (id.includes('framer-motion')) return 'vendor-motion';
            if (id.includes('i18next') || id.includes('react-i18next')) return 'vendor-i18n';
            if (id.includes('react-router') || id.includes('/react/') || id.includes('/react-dom/') || id.includes('scheduler')) {
              return 'vendor-react';
            }
            if (id.includes('lucide-react') || id.includes('axios')) return 'vendor-ui';
          }
          if (id.includes('/src/locales/kn.json')) return 'locale-kn';
          if (id.includes('/src/locales/hi.json')) return 'locale-hi';
          if (id.includes('/src/locales/en.json')) return 'locale-en';
        },
      },
    },
  },
});
