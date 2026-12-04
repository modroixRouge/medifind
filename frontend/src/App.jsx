import LandingPage from './pages/LandingPage.jsx'
import { useTheme } from './hooks/useTheme.js'
import { useScrollEffects } from './hooks/useScrollEffects.js'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import CustomerDashboardPage from './pages/CustomerDashboardPage.jsx'

// Shows the page that matches the current URL and shares the selected theme.
function App() {
  const { theme, toggleTheme } = useTheme()
  // Header shadow and fade-in sections on the landing page.
  useScrollEffects()

  const pageProps = { theme, onToggleTheme: toggleTheme }
  if (window.location.pathname === '/login') return <LoginPage {...pageProps} />
  if (window.location.pathname === '/register') return <RegisterPage {...pageProps} />
  if (window.location.pathname === '/customer/dashboard') return <CustomerDashboardPage {...pageProps} />
  return <LandingPage {...pageProps} />
}

export default App
