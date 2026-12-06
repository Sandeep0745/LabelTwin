import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server proxies API calls to FastAPI, so the browser only talks to one origin
// (deployment.md D-5: relative /api calls, no CORS or cross-site cookies).
const API_TARGET = process.env.LABELTWIN_API ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/health': API_TARGET,
      '/api': API_TARGET,
    },
  },
})
