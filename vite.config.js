import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// /api se reenvía al backend de Python (FastAPI en el puerto 8000).
// Así, con un solo puerto (5173) se puede compartir la app por un túnel de VS Code.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    allowedHosts: true,
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
