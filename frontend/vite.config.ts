import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The browser calls /api/... on this Vite server; Vite forwards it to the FastAPI backend.
// So the frontend needs no .env file and no CORS setup.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
});
