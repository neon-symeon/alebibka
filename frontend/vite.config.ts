import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// the backend in development: uv run uvicorn app.main:app --reload --port 8000 (in backend/)
const backend = 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
  server: {
    // same origin as in production, so the session cookie and Google sign-in work
    proxy: { '/api': backend, '/media': backend },
  },
})
