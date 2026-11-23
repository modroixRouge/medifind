
import { useEffect, useState } from 'react'
import AuthLayout from '../components/AuthLayout.jsx'
import { getCurrentAccount, logoutAccount } from '../api.js'

// Shows a placeholder dashboard and checks that the visitor is signed in.
export default function CustomerDashboardPage({ theme, onToggleTheme }) {
  const [account, setAccount] = useState(null)
  const [message, setMessage] = useState('Loading your account...')
  const [isSigningOut, setIsSigningOut] = useState(false)
  const [signOutMessage, setSignOutMessage] = useState('')

  let accountName = 'Your dashboard'
  if (account) {
    accountName = `Welcome, ${account.fullName.split(' ')[0]}`
  }

  let signOutButtonLabel = 'Sign out'
  if (isSigningOut) {
    signOutButtonLabel = 'Signing out...'
  }

  // Checks the session on page load and sends signed-out visitors to login.
  useEffect(() => {
    let isPageOpen = true

    getCurrentAccount()
      .then((currentAccount) => {
        if (!isPageOpen) return
        if (!currentAccount) {
          window.location.replace('/login')
          return
        }
        setAccount(currentAccount)
        setMessage('')
      })
      .catch(() => {
        if (isPageOpen) setMessage('We could not load your account. Please return home and try again.')
      })

    return () => {
      isPageOpen = false
    }
  }, [])

  // Ends the account session and returns the customer to the home page.
  async function signOut() {
    setIsSigningOut(true)
    setSignOutMessage('')
    try {
      await logoutAccount()
      window.location.replace('/')
    } catch (error) {
      setSignOutMessage(error.message)
      setIsSigningOut(false)
    }
  }

  return (
    <AuthLayout theme={theme} onToggleTheme={onToggleTheme}>
      <section className="auth-card dashboard-placeholder" aria-labelledby="dashboard-title">
        <p className="eyebrow">Customer account</p>
        <h1 id="dashboard-title">{accountName}</h1>
        {message && <p className="auth-intro" role="status">{message}</p>}
        {!message && (
          <>
            <p className="auth-intro">Your customer dashboard is planned, but its features are not available yet.</p>
            <a className="header-register auth-submit auth-link-button" href="/">Search medicines and pharmacies</a>
            <button className="dashboard-signout" type="button" onClick={signOut} disabled={isSigningOut}>
              {signOutButtonLabel}
            </button>
            {signOutMessage && <p className="auth-message" role="alert">{signOutMessage}</p>}
          </>
        )}
      </section>
    </AuthLayout>
  )
}
