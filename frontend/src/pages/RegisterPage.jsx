import { useState } from 'react'
import AuthLayout from '../components/AuthLayout.jsx'
import { registerAccount } from '../api.js'

// Shows the customer registration form and requires a saved default location.
export default function RegisterPage({ theme, onToggleTheme }) {
  const [details, setDetails] = useState({
    fullName: '', email: '', phone: '', password: '', confirmPassword: '',
    addressLine: '', digitalAddress: '',
  })
  const [coordinates, setCoordinates] = useState(null)
  const [locationMessage, setLocationMessage] = useState('')
  const [isFindingLocation, setIsFindingLocation] = useState(false)
  const [message, setMessage] = useState('')
  const [createdEmail, setCreatedEmail] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  let locationButtonLabel = 'Choose my current location'
  if (coordinates) {
    locationButtonLabel = 'Update selected location'
  }
  if (isFindingLocation) {
    locationButtonLabel = 'Finding your location...'
  }

  let locationStatus = 'Choose a location to continue.'
  if (coordinates) {
    locationStatus = 'Your current location is selected.'
  }

  let submitButtonLabel = 'Create account'
  if (isSubmitting) {
    submitButtonLabel = 'Creating account...'
  }

  // Updates the matching form value whenever the customer types.
  function updateField(event) {
    setDetails({ ...details, [event.target.name]: event.target.value })
  }

  // Asks the browser for the device's current location for the Home address.
  function chooseCurrentLocation() {
    if (!navigator.geolocation) {
      setLocationMessage('This browser cannot provide your location. Allow location access in a supported browser to create an account.')
      return
    }

    setIsFindingLocation(true)
    setLocationMessage('')
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCoordinates({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        })
        setLocationMessage('Your default location is selected.')
        setIsFindingLocation(false)
      },
      () => {
        setLocationMessage('We could not get your location. Allow location access and try again to continue registration.')
        setIsFindingLocation(false)
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    )
  }

  // Checks required form details and sends them to Java to create the account.
  async function handleSubmit(event) {
    event.preventDefault()
    setMessage('')
    if (!coordinates) {
      setMessage('Choose your default location before creating your account.')
      return
    }
    if (details.password !== details.confirmPassword) {
      setMessage('The passwords do not match.')
      return
    }
    setIsSubmitting(true)
    try {
      const account = await registerAccount({
        fullName: details.fullName,
        email: details.email,
        phone: details.phone,
        password: details.password,
        addressLine: details.addressLine,
        digitalAddress: details.digitalAddress,
        latitude: coordinates.latitude,
        longitude: coordinates.longitude,
      })
      setCreatedEmail(account.email)
    } catch (error) {
      setMessage(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout theme={theme} onToggleTheme={onToggleTheme} wide>
      <section className="auth-card" aria-labelledby="register-title">
        {createdEmail && (
          <>
            <p className="eyebrow">Account created</p>
            <h1 id="register-title">You’re ready to sign in.</h1>
            <p className="auth-intro">Your customer account was created for {createdEmail}.</p>
            <a className="header-register auth-submit auth-link-button" href="/login">Continue to sign in</a>
          </>
        )}
        {!createdEmail && (
          <>
            <p className="eyebrow">Create an account</p>
            <h1 id="register-title">Join MediFind</h1>
            <p className="auth-intro">Create a customer account to get ready for ordering.</p>
            <form className="auth-form register-form" onSubmit={handleSubmit}>
              <div className="register-details">
                <label htmlFor="register-name">Full name</label>
                <input id="register-name" name="fullName" autoComplete="name" maxLength="150" required value={details.fullName} onChange={updateField} />
                <label htmlFor="register-email">Email address</label>
                <input id="register-email" name="email" type="email" autoComplete="email" maxLength="255" required value={details.email} onChange={updateField} />
                <label htmlFor="register-phone">Phone number</label>
                <input id="register-phone" name="phone" type="tel" autoComplete="tel" maxLength="30" required value={details.phone} onChange={updateField} />
                <label htmlFor="register-password">Password</label>
                <input id="register-password" name="password" type="password" autoComplete="new-password" minLength="12" required value={details.password} onChange={updateField} />
                <span className="auth-help">Use at least 12 characters.</span>
                <label htmlFor="register-confirm-password">Confirm password</label>
                <input id="register-confirm-password" name="confirmPassword" type="password" autoComplete="new-password" minLength="12" required value={details.confirmPassword} onChange={updateField} />
              </div>
              <div className="location-setup" aria-labelledby="location-setup-title">
                <h2 id="location-setup-title">Set your default location <span>(required)</span></h2>
                <p className="auth-help">MediFind uses this location to find nearby medicines and pharmacies.</p>
                <label htmlFor="register-address">Street, area, or directions</label>
                <textarea id="register-address" name="addressLine" autoComplete="street-address" rows="3"
                  required value={details.addressLine} onChange={updateField} />
                <label htmlFor="register-digital-address">GhanaPost GPS address <span>(optional)</span></label>
                <input id="register-digital-address" name="digitalAddress" maxLength="50"
                  placeholder="For example, GA-123-4567" value={details.digitalAddress} onChange={updateField} />
                <button className="location-choice-button" type="button" onClick={chooseCurrentLocation} disabled={isFindingLocation}>
                  {locationButtonLabel}
                </button>
                <p className="location-selection-status" role="status">
                  {locationStatus}
                </p>
                <p className="location-privacy-note">Your browser will ask permission. The selected coordinates and address will be saved as your default Home location.</p>
                {locationMessage && <p className="auth-help" role="status">{locationMessage}</p>}
              </div>
              {message && <p className="auth-message" role="alert">{message}</p>}
              <button className="header-register auth-submit" type="submit" disabled={isSubmitting}>
                {submitButtonLabel}
              </button>
            </form>
          </>
        )}
        <p className="auth-switch">Already have an account? <a href="/login">Sign in</a></p>
      </section>
    </AuthLayout>
  )
}
