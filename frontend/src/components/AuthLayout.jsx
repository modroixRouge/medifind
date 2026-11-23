import ThemeToggle from './ThemeToggle.jsx'

// Provides the shared header, theme button, and content area for account pages.
export default function AuthLayout({ theme, onToggleTheme, wide = false, children }) {
  let contentClassName = 'auth-content'
  if (wide) {
    contentClassName = 'auth-content auth-content-wide'
  }

  return (
    <main className="auth-page">
      <header className="auth-header">
        <a className="brand" href="/" aria-label="MediFind home">
          <img src="/medifind-mark.svg" alt="" width="38" height="38" />
          <span>MediFind</span>
        </a>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </header>
      <div className={contentClassName}>{children}</div>
      <p className="auth-footer"><a href="/">Return to medicine search</a></p>
    </main>
  )
}
