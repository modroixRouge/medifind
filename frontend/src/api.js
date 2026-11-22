const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080'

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

export async function findNearbyMedicines(latitude, longitude) {
  return getNearbyCatalog('medicines', latitude, longitude)
}

async function searchCatalog(catalogType, query) {
  const searchUrl = new URL(`${apiBaseUrl}/api/catalog/${catalogType}`)
  searchUrl.searchParams.set('query', query)

  const response = await fetch(searchUrl)
  if (!response.ok) {
    throw new Error('Search is temporarily unavailable. Please try again.')
  }

  return response.json()
}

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
