import { useEffect, useState } from 'react'

const THEME_STORAGE_KEY = 'medifind-theme'

// Reads the visitor's saved light or dark choice from browser storage.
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

// Chooses the light or dark appearance currently set on the visitor's device.
function getSystemTheme() {
  if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }

  return 'light'
}

// Keeps the page theme in sync with the saved choice or device preference.
export function useTheme() {
  const [theme, setTheme] = useState(() => getSavedTheme() || getSystemTheme())

  useEffect(() => {
    document.documentElement.dataset.theme = theme

    const themeColor = document.querySelector('meta[name="theme-color"]')
    if (themeColor) {
      if (theme === 'dark') {
        themeColor.content = '#141914'
      } else {
        themeColor.content = '#2f7047'
      }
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
        if (event.matches) {
          setTheme('dark')
        } else {
          setTheme('light')
        }
      }
    }

    systemTheme.addEventListener('change', followSystemTheme)

    return () => systemTheme.removeEventListener('change', followSystemTheme)
  }, [])

  // Changes the page theme and remembers the visitor's choice when possible.
  function toggleTheme() {
    let nextTheme = 'dark'
    if (theme === 'dark') {
      nextTheme = 'light'
    }

    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme)
    } catch {
      // The selected theme still changes for this visit if storage is unavailable.
    }

    setTheme(nextTheme)
  }

  return { theme, toggleTheme }
}
