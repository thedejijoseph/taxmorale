import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Where the dev proxy forwards /api. dev.sh sets this so the API port stays
// configurable; hardcoding it silently breaks the proxy on any other port.
const apiTarget = process.env.TAXMORALE_API_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    // IPv4 explicitly. Vite otherwise binds ::1 only, so anything reaching for
    // 127.0.0.1 — scripts, health checks, some tooling — fails to connect.
    host: '127.0.0.1',
    // Local dev only. In production a single uvicorn process serves both this
    // app and the API, so every fetch uses a bare /api/... path with no base URL.
    proxy: { '/api': apiTarget },
  },
})
