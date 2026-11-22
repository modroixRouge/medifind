import { useEffect, useState } from 'react'

const THEME_STORAGE_KEY = 'medifind-theme'

function getSavedTheme() {
  try {
    const savedTheme = window.localStorage.getItem(THEME_STORAGE_KEY)

    if (savedTheme === 'light' || savedTheme === 'dark') {
      return savedTheme
    }
  } catch {
    // The site can still follow the device theme if browser storage is unavailable.
  }

  return null
}

function getSystemTheme() {
  if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }

  return 'light'
}

export function useTheme() {
  const [theme, setTheme] = useState(() => getSavedTheme() || getSystemTheme())

  useEffect(() => {
    document.documentElement.dataset.theme = theme

    const themeColor = document.querySelector('meta[name="theme-color"]')
    if (themeColor) {
      themeColor.content = theme === 'dark' ? '#141914' : '#2f7047'
    }
  }, [theme])

  useEffect(() => {
    if (!window.matchMedia) {
      return undefined
    }

    const systemTheme = window.matchMedia('(prefers-color-scheme: dark)')

    function followSystemTheme(event) {
      // Only follow system changes while the visitor has not chosen a theme.
      if (!getSavedTheme()) {
        setTheme(event.matches ? 'dark' : 'light')
      }
    }

    systemTheme.addEventListener('change', followSystemTheme)

    return () => systemTheme.removeEventListener('change', followSystemTheme)
  }, [])

  function toggleTheme() {
    const nextTheme = theme === 'dark' ? 'light' : 'dark'

    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme)
    } catch {
      // The selected theme still changes for this visit if storage is unavailable.
    }

    setTheme(nextTheme)
  }

  return { theme, toggleTheme }
}
