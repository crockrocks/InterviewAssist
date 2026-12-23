import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// BASE_PATH lets the build live under a sub-path, e.g. /interviewassist/ behind the preview gateway.
export default defineConfig({
  base: process.env.BASE_PATH || '/',
  plugins: [react()],
  // Same origin as the API in development too, so the session cookie works the same way everywhere.
  // changeOrigin stays off: the API compares Origin with Host to refuse requests from other sites.
  server: { proxy: { '/api': { target: process.env.API_URL || 'http://127.0.0.1:8000', changeOrigin: false } } },
});
