import React from 'react'
import { createRoot } from 'react-dom/client'
import { registerSW } from 'virtual:pwa-register'
import App from './App.jsx'
import './style.css'

// Register the service worker so the built PWA can open its cached app shell offline.
registerSW({ immediate: true })

// Mounts the React app inside the root element in index.html.
createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
