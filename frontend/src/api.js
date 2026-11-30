// In development, the browser uses Vite's address and Vite forwards /api to Spring Boot.
// In production, VITE_API_BASE_URL can point directly to a separately hosted API.
let apiBaseUrl = window.location.origin
if (!import.meta.env.DEV && import.meta.env.VITE_API_BASE_URL) {
  apiBaseUrl = import.meta.env.VITE_API_BASE_URL
}

// Build a Google Maps directions link using the customer's current location when available.
export function getGoogleMapsDirectionsUrl(latitude, longitude, startLatitude, startLongitude) {
  const directionsUrl = new URL('https://www.google.com/maps/dir/')
  directionsUrl.searchParams.set('api', '1')
  directionsUrl.searchParams.set('destination', `${latitude},${longitude}`)
  if (startLatitude != null && startLongitude != null) {
    directionsUrl.searchParams.set('origin', `${startLatitude},${startLongitude}`)
  }

  return directionsUrl.toString()
}

// Opens directions from the device's current location to the selected pharmacy.
export function openGoogleMapsDirections(latitude, longitude) {
  // Open a blank tab immediately so the browser allows the later map redirect.
  const directionsTab = window.open('about:blank', '_blank')

  function openDirections(url) {
    if (directionsTab) {
      directionsTab.opener = null
      directionsTab.location.href = url
      return
    }

    // Use the current tab if the browser blocked the new tab.
    window.location.assign(url)
  }

  const destinationOnlyUrl = getGoogleMapsDirectionsUrl(latitude, longitude)
  if (!navigator.geolocation) {
    openDirections(destinationOnlyUrl)
    return
  }

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const currentLocationUrl = getGoogleMapsDirectionsUrl(
        latitude,
        longitude,
        position.coords.latitude,
        position.coords.longitude,
      )
      openDirections(currentLocationUrl)
    },
    () => {
      // Google Maps can still open the destination if location access is unavailable.
      openDirections(destinationOnlyUrl)
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
  )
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
    if (path === '/api/auth/login' && response.status === 401) {
      throw new Error('Email or password is incorrect, or this account is inactive. Check the details and try again.')
    }

    // Read the response once so JSON errors and plain-text proxy errors both work.
    const responseText = await response.text()
    let problem = {}
    try {
      problem = JSON.parse(responseText)
    } catch (error) {
      // Vite can return plain text when it cannot connect to the Spring Boot API.
    }

    if (problem.detail) {
      throw new Error(problem.detail)
    }
    if (problem.message) {
      throw new Error(problem.message)
    }
    if (responseText.toLowerCase().includes('proxy')
      || responseText.toLowerCase().includes('econnrefused')) {
      throw new Error('Could not reach the MediFind API. Start Spring Boot in the backend folder, then try again.')
    }

    throw new Error(`The MediFind API returned an error (${response.status}). Please try again.`)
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

// Sends signed-in dashboard requests with the browser's session cookie.
async function sendCustomerRequest(path, method = 'GET', details = null) {
  const requestOptions = {
    method,
    credentials: 'include',
    headers: {},
  }

  let response
  try {
    if (method !== 'GET') {
      const csrf = await getCsrfToken()
      requestOptions.headers[csrf.headerName] = csrf.token
    }
    if (details != null) {
      requestOptions.headers['Content-Type'] = 'application/json'
      requestOptions.body = JSON.stringify(details)
    }
    response = await fetch(`${apiBaseUrl}${path}`, requestOptions)
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error('Could not reach the MediFind API. Make sure Spring Boot is running on port 8080.')
    }
    throw error
  }

  if (!response.ok) {
    const responseText = await response.text()
    let problem = {}
    try {
      problem = JSON.parse(responseText)
    } catch (error) {
      // Some server errors use plain text instead of JSON.
    }

    if (problem.detail) {
      throw new Error(problem.detail)
    }
    if (problem.message) {
      throw new Error(problem.message)
    }
    throw new Error(`The dashboard request failed (${response.status}). Please try again.`)
  }

  if (response.status === 204) {
    return null
  }
  return response.json()
}

// Loads this customer's saved cart from the Java backend.
export function getCustomerCart() {
  return sendCustomerRequest('/api/customer/cart')
}

// Saves a medicine and quantity in the customer's pharmacy cart.
export function addCustomerCartItem(details) {
  return sendCustomerRequest('/api/customer/cart/items', 'POST', details)
}

// Saves an edited cart quantity after the customer changes it.
export function updateCustomerCartItem(inventoryId, quantity) {
  return sendCustomerRequest(`/api/customer/cart/items/${inventoryId}`, 'PUT', { quantity })
}

// Removes one medicine from the customer's saved cart.
export function removeCustomerCartItem(inventoryId) {
  return sendCustomerRequest(`/api/customer/cart/items/${inventoryId}`, 'DELETE')
}

// Loads the customer's saved reminders, including all times chosen for each reminder.
export function getCustomerReminders() {
  return sendCustomerRequest('/api/customer/reminders')
}

// Saves a dose or refill reminder and its list of daily times for this customer.
export function addCustomerReminder(details) {
  return sendCustomerRequest('/api/customer/reminders', 'POST', details)
}

// Deletes one of the customer's saved reminder entries.
export function removeCustomerReminder(reminderId) {
  return sendCustomerRequest(`/api/customer/reminders/${reminderId}`, 'DELETE')
}

// Loads recent in-app notifications and the customer's unread notification count.
export function getCustomerNotifications() {
  return sendCustomerRequest('/api/customer/notifications')
}

// Marks one of the customer's in-app notifications as read.
export function markCustomerNotificationAsRead(notificationId) {
  return sendCustomerRequest(`/api/customer/notifications/${notificationId}/read`, 'PATCH')
}

// Marks all of the customer's in-app notifications as read.
export function markAllCustomerNotificationsAsRead() {
  return sendCustomerRequest('/api/customer/notifications/read-all', 'PATCH')
}

// Loads order progress entries owned by the signed-in customer.
export function getCustomerOrders() {
  return sendCustomerRequest('/api/customer/orders')
}

// Loads prescription review status without exposing private file-storage keys.
export function getCustomerPrescriptions() {
  return sendCustomerRequest('/api/customer/prescriptions')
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
