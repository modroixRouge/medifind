import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    // Creates the installable PWA and keeps its cached files up to date.
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['medifind-mark.svg', 'pwa-192.png', 'pwa-512.png'],
      manifest: {
        name: 'MediFind',
        short_name: 'MediFind',
        description: 'Find medicines and pharmacies in Ghana.',
        theme_color: '#2f7047',
        background_color: '#faf9f5',
        display: 'standalone',
        start_url: '/',
        icons: [
          {
            src: '/pwa-192.png',
            sizes: '192x192',
            type: 'image/png',
          },
          {
            src: '/pwa-512.png',
            sizes: '512x512',
            type: 'image/png',
          },
          {
            src: '/medifind-mark.svg',
            sizes: 'any',
            type: 'image/svg+xml',
            purpose: 'any maskable',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,svg,webmanifest}'],
      },
    }),
  ],
  server: {
    port: 5173,
    // Forwards browser API calls to Spring Boot while developing locally.
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
    },
  },
})
