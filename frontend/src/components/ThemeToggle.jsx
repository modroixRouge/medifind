// Draws the moon symbol used on the dark-mode button.
function MoonIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
      <path d="M20.2 15.1A8.5 8.5 0 0 1 8.9 3.8 8.5 8.5 0 1 0 20.2 15.1Z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
    </svg>
  )
}

// Draws the sun symbol used on the light-mode button.
function SunIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
      <circle cx="12" cy="12" r="4" stroke="currentColor" strokeWidth="1.7" />
      <path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  )
}

// Shows a button that lets the visitor switch between light and dark themes.
export default function ThemeToggle({ theme, onToggle }) {
  let modeLabel = 'Dark mode'
  let nextModeLabel = 'light'
  if (theme === 'dark') {
    modeLabel = 'Light mode'
    nextModeLabel = 'dark'
  }

  return (
    <button
      className="theme-toggle"
      type="button"
      aria-pressed={theme === 'dark'}
      aria-label={`Switch to ${nextModeLabel} mode`}
      onClick={onToggle}
    >
      {theme === 'dark' && <SunIcon />}
      {theme !== 'dark' && <MoonIcon />}
      <span>{modeLabel}</span>
    </button>
  )
}
