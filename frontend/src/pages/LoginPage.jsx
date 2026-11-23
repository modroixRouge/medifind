import { useState } from 'react'
import AuthLayout from '../components/AuthLayout.jsx'
import { loginAccount } from '../api.js'

// Shows the sign-in form and sends its email and password to the Java API.
export default function LoginPage({ theme, onToggleTheme }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  let submitButtonLabel = 'Sign in'
  if (isSubmitting) {
    submitButtonLabel = 'Signing in...'
  }

  // Submits the form, then opens the dashboard when Java accepts the login.
  async function handleSubmit(event) {
    event.preventDefault()
    setMessage('')
    setIsSubmitting(true)
    try {
      await loginAccount({ email, password })
      window.location.assign('/customer/dashboard')
    } catch (error) {
      setMessage(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout theme={theme} onToggleTheme={onToggleTheme}>
      <section className="auth-card" aria-labelledby="login-title">
        <p className="eyebrow">Welcome back</p>
        <h1 id="login-title">Sign in to MediFind</h1>
        <p className="auth-intro">Use the email and password linked to your customer account.</p>
        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="login-email">Email address</label>
          <input id="login-email" type="email" autoComplete="email" required value={email}
            onChange={(event) => setEmail(event.target.value)} />
          <label htmlFor="login-password">Password</label>
          <input id="login-password" type="password" autoComplete="current-password" required value={password}
            onChange={(event) => setPassword(event.target.value)} />
          {message && <p className="auth-message" role="alert">{message}</p>}
          <button className="header-register auth-submit" type="submit" disabled={isSubmitting}>
            {submitButtonLabel}
          </button>
        </form>
        <p className="auth-switch">New to MediFind? <a href="/register">Create a customer account</a></p>
      </section>
    </AuthLayout>
  )
}
