import LandingPage from './pages/LandingPage.jsx'
import { useTheme } from './hooks/useTheme.js'

function App() {
  const { theme, toggleTheme } = useTheme()

  return <LandingPage theme={theme} onToggleTheme={toggleTheme} />
}

export default App
