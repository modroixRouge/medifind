// In development, the browser uses Vite's address and Vite forwards /api to Spring Boot.
// In production, VITE_API_BASE_URL can point directly to a separately hosted API.
let apiBaseUrl = window.location.origin
if (!import.meta.env.DEV && import.meta.env.VITE_API_BASE_URL) {
  apiBaseUrl = import.meta.env.VITE_API_BASE_URL
}

// Build a Google Maps directions link to a pharmacy's latitude and longitude.
export function getGoogleMapsDirectionsUrl(latitude, longitude) {
  const directionsUrl = new URL('https://www.google.com/maps/dir/')
  directionsUrl.searchParams.set('api', '1')
  directionsUrl.searchParams.set('destination', `${latitude},${longitude}`)

  return directionsUrl.toString()
}

// Read the CSRF token that Spring Security requires for account changes.
async function getCsrfToken() {
  const response = await fetch(`${apiBaseUrl}/api/auth/csrf`, { credentials: 'include' })
  if (!response.ok) throw new Error('Could not prepare a secure account request.')
  return response.json()
}

// Sends account form data to the API and explains common request failures.
async function sendAccountRequest(path, details) {
  let response
  try {
    const csrf = await getCsrfToken()
    response = await fetch(`${apiBaseUrl}${path}`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', [csrf.headerName]: csrf.token },
      body: JSON.stringify(details),
    })
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error('Could not reach the MediFind API. Make sure Spring Boot is running on port 8080.')
    }
    throw error
  }

  if (!response.ok) {
    const problem = await response.json().catch(() => ({}))
    throw new Error(problem.detail || 'We could not complete that request. Please try again.')
  }
  if (response.status === 204) {
    return null
  }
  return response.json()
}

// Creates a customer account by sending the registration form to Java.
export function registerAccount(details) {
  return sendAccountRequest('/api/auth/register', details)
}

// Sends the sign-in form to Java and starts the account session.
export function loginAccount(details) {
  return sendAccountRequest('/api/auth/login', details)
}

// Asks Java to end the current signed-in session.
export function logoutAccount() {
  return sendAccountRequest('/api/auth/logout', {})
}

// Asks Java whether this browser already has a signed-in customer session.
export async function getCurrentAccount() {
  const response = await fetch(`${apiBaseUrl}/api/auth/me`, { credentials: 'include' })
  if (response.status === 401) return null
  if (!response.ok) throw new Error('Could not check your account right now.')
  return response.json()
}

// Ask the Spring Boot API whether it is running.
export async function getApiStatus() {
  const response = await fetch(`${apiBaseUrl}/api/health`)

  if (!response.ok) {
    throw new Error('The MediFind API did not respond successfully.')
  }

  return response.json()
}

// Search the public medicine catalogue without asking the visitor to sign in.
export async function searchMedicines(query) {
  return searchCatalog('medicines', query)
}

// Search pharmacies that have been verified by the platform.
export async function searchPharmacies(query) {
  return searchCatalog('pharmacies', query)
}

// Ask the API for nearby results after the visitor shares their current location.
export async function findNearbyPharmacies(latitude, longitude) {
  return getNearbyCatalog('pharmacies', latitude, longitude)
}

// Requests nearby medicines using the visitor's latitude and longitude.
export async function findNearbyMedicines(latitude, longitude) {
  return getNearbyCatalog('medicines', latitude, longitude)
}

// Builds a search request, sends it to Java, and returns the result list.
async function searchCatalog(catalogType, query) {
  const searchUrl = new URL(`${apiBaseUrl}/api/catalog/${catalogType}`)
  searchUrl.searchParams.set('query', query)

  const response = await fetch(searchUrl)
  if (!response.ok) {
    throw new Error('Search is temporarily unavailable. Please try again.')
  }

  return response.json()
}

// Builds a location search request and returns the nearby result list.
async function getNearbyCatalog(catalogType, latitude, longitude) {
  const nearbyUrl = new URL(`${apiBaseUrl}/api/catalog/nearby/${catalogType}`)
  nearbyUrl.searchParams.set('latitude', latitude)
  nearbyUrl.searchParams.set('longitude', longitude)
  nearbyUrl.searchParams.set('radiusMeters', 5000)

  const response = await fetch(nearbyUrl)
  if (!response.ok) {
    throw new Error('Nearby results are temporarily unavailable. Please try again.')
  }

  return response.json()
}
