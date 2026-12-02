import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    rolldownOptions: {
      output: {
        // three.js is ~600 kB of the bundle and changes only on upgrade: its own file stays
        // cached across app deploys instead of being re-downloaded with every change
        codeSplitting: { groups: [{ name: 'three', test: /node_modules[\/]three/ }] },
      },
    },
  },
  // Tunnel targets 127.0.0.1:4173; "localhost" binds IPv6 ::1 only on Windows -> 502
  preview: { host: '127.0.0.1' },
  server: {
    allowedHosts: ['twinlab.omnitex.app'], // Cloudflare Tunnel hostname; preview inherits it
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
      },
    },
  },
})
