import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Where the dev proxy forwards /api. dev.sh sets this so the API port stays
// configurable; hardcoding it silently breaks the proxy on any other port.
const apiTarget = process.env.TAXMORALE_API_TARGET || 'http://127.0.0.1:2001'

// When dev.sh is driving, the browser reaches this server through Caddy on a
// different port, so the HMR client has to be told where to open its websocket
// — it defaults to the server's own port, which the browser cannot reach.
const hmrPort = process.env.TAXMORALE_HMR_PORT

export default defineConfig({
  plugins: [react()],
  server: {
    // IPv4 explicitly. Vite otherwise binds ::1 only, so anything reaching for
    // 127.0.0.1 — scripts, health checks, some tooling — fails to connect.
    host: '127.0.0.1',
    ...(hmrPort ? { hmr: { clientPort: Number(hmrPort) } } : {}),
    // Only used when running `npm run dev` directly. Under dev.sh, Caddy owns
    // this routing; either way the app sees one origin and its bare /api/...
    // paths work as they do in production.
    proxy: { '/api': apiTarget },
  },
})
