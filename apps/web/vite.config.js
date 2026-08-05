import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // Local dev only. In production the API is same-origin behind Caddy, so
    // every fetch in the app uses a bare /api/... path with no base URL.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
