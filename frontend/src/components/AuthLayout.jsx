import ThemeToggle from './ThemeToggle.jsx'

export default function AuthLayout({ theme, onToggleTheme, wide = false, children }) {
  return (
    <main className="auth-page">
      <header className="auth-header">
        <a className="brand" href="/" aria-label="MediFind home">
          <img src="/medifind-mark.svg" alt="" width="38" height="38" />
          <span>MediFind</span>
        </a>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </header>
      <div className={wide ? 'auth-content auth-content-wide' : 'auth-content'}>{children}</div>
      <p className="auth-footer"><a href="/">Return to medicine search</a></p>
    </main>
  )
}
