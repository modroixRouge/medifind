import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig(({ mode }) => {
  // Use the backend address from frontend/.env, or use this computer by default.
  const environment = loadEnv(mode, process.cwd(), 'VITE_')
  let backendAddress = environment.VITE_API_BASE_URL
  if (!backendAddress) {
    backendAddress = 'http://localhost:8080'
  }

  return {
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
      // Let phones and other computers reach Vite through this computer's IP address.
      host: '0.0.0.0',
      port: 5173,
      // Forward browser API requests to the Java backend without opening CORS to every IP.
      proxy: {
        '/api': {
          target: backendAddress,
          changeOrigin: true,
          configure(proxy) {
            // The request goes through Vite, so the backend does not need a browser origin here.
            proxy.on('proxyReq', (proxyRequest) => {
              proxyRequest.removeHeader('origin')
            })
          },
        },
      },
    },
  }
})
