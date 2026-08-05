import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // Local dev only. In production a single uvicorn process serves both this
    // app and the API, so every fetch uses a bare /api/... path with no base URL.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
