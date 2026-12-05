import { useEffect, useState } from 'react'
import ThemeToggle from '../components/ThemeToggle.jsx'
import SearchCategoryTabs from '../components/SearchCategoryTabs.jsx'
import {
  findNearbyMedicines,
  findNearbyPharmacies,
  getGoogleMapsDirectionsUrl,
  getCurrentAccount,
  logoutAccount,
  searchMedicines,
  searchPharmacies,
} from '../api.js'

// Draws the small pharmacy symbol used in the page's feature cards.
function PharmacyIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" fill="none">
      <path d="M5 27h22M8 27V9h16v18M12 9V5h8v4M12 15h8M16 11v8m-5 8v-4h4v4m3 0v-4h4v4" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

// Draws the symbol that represents prescription support.
function PrescriptionIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" fill="none">
      <path d="M10 4h9l6 6v18H10a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3Z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
      <path d="M19 4v7h6M12 17h10m-10 5h7" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  )
}

// Draws the symbol that represents medicine delivery.
function DeliveryIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" fill="none">
      <path d="M4 9h15v14H4zM19 14h5l4 5v4h-9z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
      <circle cx="10" cy="24" r="2.5" fill="var(--color-paper)" stroke="currentColor" strokeWidth="1.7" />
      <circle cx="23" cy="24" r="2.5" fill="var(--color-paper)" stroke="currentColor" strokeWidth="1.7" />
      <path d="M22 14v5h6" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
    </svg>
  )
}

// Draws the shield symbol used for trust and safety information.
function ShieldIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
      <path d="M12 3 19 6v5c0 4.6-3 8-7 10-4-2-7-5.4-7-10V6l7-3Z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="m9 12 2 2 4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

// Marks the selected search button so its style shows the current choice.
function getSearchTypeClass(currentType, buttonType) {
  if (currentType === buttonType) {
    return 'search-type active'
  }
  return 'search-type'
}

// Chooses a style class that matches whether a pharmacy is open.
function getOpenStatusClass(isOpen) {
  if (isOpen) {
    return 'open-status is-open'
  }
  return 'open-status'
}

// Draws a decorative location image for the nearby search section.
function LocationIllustration() {
  return (
    <div className="location-illustration" aria-hidden="true">
      <svg className="illustration-map" viewBox="0 0 540 380" preserveAspectRatio="xMidYMid slice">
        <path className="map-block" d="M0 0h170l24 47-41 39-6 67-76 28-31-42-40 4V0Z" />
        <path className="map-block map-block-alt" d="m214 0 112 0 13 51 65 23-33 52-49 1-36 61-70-26-24-62 41-53-19-47Z" />
        <path className="map-block" d="m421 0 119 0v129l-56 14-42-41-39-6 33-56-15-40Z" />
        <path className="map-block map-block-alt" d="M0 183 82 165l42 52-11 51-61 30-52-31v-84Z" />
        <path className="map-block" d="m153 183 74-28 61 23 27 66-42 52-77-13-51-38 8-62Z" />
        <path className="map-block map-block-alt" d="m368 140 49 3 37 41 70-18 16 84-63 24-25 65-90-13-23-67 32-53-3-66Z" />
        <path className="map-block" d="m0 281 53 17 60-28 46 38 38 0 15 72H0v-99Z" />
        <path className="map-block map-block-alt" d="m228 306 44-34 58 12 31 55 70-12 28 53H214l14-74Z" />
        <path className="map-road" d="M-15 98 111 129l96-41 85 33 96-18 172 57M49-20l42 138-9 99 73 99 17 87m119-425-13 120 52 83-23 93 62 114M456-14l-31 117 45 73-31 82 30 133" />
        <path className="map-route" d="M118 243c36-53 78-75 131-65 49 10 63 62 108 58 35-3 49-32 76-51" />
        <circle className="map-stop" cx="119" cy="243" r="7" />
        <circle className="map-stop" cx="357" cy="236" r="7" />
        <g className="map-pin" transform="translate(270 168)">
          <path d="M0 33s24-24 24-39a24 24 0 1 0-48 0c0 15 24 39 24 39Z" />
          <circle cx="0" cy="-7" r="8" />
        </g>
      </svg>

      <div className="illustration-note note-one">Search nearby</div>
      <div className="illustration-note note-two">Pharmacy options</div>
      <div className="illustration-center-mark">+</div>
    </div>
  )
}

// Shows a static map illustration; pharmacy cards provide directions separately.
function NearbyMapPreview() {
  return (
    <div className="nearby-map-preview">
      <div className="nearby-map-heading">
        <div>
          <h3>Map preview</h3>
          <p>See where nearby pharmacies and your location could appear.</p>
        </div>
        <span className="map-preview-badge">Mockup · not live</span>
      </div>

      <div
        className="nearby-map-canvas"
        role="img"
        aria-label="Illustration of a map with a customer location and two sample pharmacy markers. It does not show real places."
      >
        <svg className="nearby-map-drawing" viewBox="0 0 960 420" aria-hidden="true">
          <rect width="960" height="420" className="map-land" />
          <path className="map-area map-area-one" d="M20 22h234v120H20zM302 24h170v122H302zM529 21h190v133H529zM765 25h170v120H765z" />
          <path className="map-area map-area-two" d="M22 190h205v184H22zM276 190h196v184H276zM527 191h198v184H527zM775 187h158v190H775z" />
          <path className="map-preview-road" d="M0 166h960M0 391h960M268 0v420M498 0v420M746 0v420" />
          <path className="map-preview-small-road" d="M0 70h960M0 300h960M115 0v420M390 0v420M620 0v420M850 0v420" />
          <path className="map-preview-route" d="M345 274c55-75 120-80 181-23 46 43 91 38 137-24" />
          <circle className="map-preview-route-point" cx="345" cy="274" r="8" />
          <circle className="map-preview-route-point" cx="663" cy="227" r="8" />
          <g className="map-preview-pharmacy-pin" transform="translate(350 165)">
            <circle r="19" />
            <path d="M0-9v18M-9 0h18" />
          </g>
          <g className="map-preview-pharmacy-pin" transform="translate(665 165)">
            <circle r="19" />
            <path d="M0-9v18M-9 0h18" />
          </g>
          <g className="map-preview-user-pin" transform="translate(345 274)">
            <circle r="20" />
            <circle r="7" />
          </g>
        </svg>

        <div className="map-preview-place place-one">Sample pharmacy</div>
        <div className="map-preview-place place-two">Sample pharmacy</div>
        <div className="map-preview-place place-user">Your location</div>
        <div className="map-preview-controls" aria-hidden="true">
          <span>+</span>
          <span>−</span>
        </div>
        <span className="map-preview-stamp">Illustrative locations</span>
      </div>

      <p className="map-preview-disclaimer">
        This is a static mockup. It does not show real pharmacies or your current location. Use a pharmacy card's Navigate button for directions.
      </p>
    </div>
  )
}

// Builds a Google Maps directions link using the pharmacy's saved map coordinates.
function PharmacyNavigationLink({ pharmacyName, latitude, longitude, compact = false }) {
  const directionsUrl = getGoogleMapsDirectionsUrl(latitude, longitude)

  let linkClass = 'navigate-link'
  if (compact) {
    linkClass = 'small-navigate-link'
  }

  return (
    <a
      className={linkClass}
      href={directionsUrl}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Get directions to ${pharmacyName}`}
    >
      Navigate
    </a>
  )
}

// Shows public search, nearby results, and sign-in links on the home page.
function LandingPage({ theme, onToggleTheme }) {
  const [searchType, setSearchType] = useState('medicines')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchMessage, setSearchMessage] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [noticeType, setNoticeType] = useState('')
  const [signOutMessage, setSignOutMessage] = useState('')
  const [account, setAccount] = useState(null)
  const [accountLoaded, setAccountLoaded] = useState(false)
  const [nearbyPharmacies, setNearbyPharmacies] = useState([])
  const [nearbyMedicines, setNearbyMedicines] = useState([])
  const [nearbyCategory, setNearbyCategory] = useState('medicines')
  const [selectedQuantities, setSelectedQuantities] = useState({})
  const [nearbyStatus, setNearbyStatus] = useState('idle')
  const [nearbyMessage, setNearbyMessage] = useState('')

  let searchFieldLabel = 'Medicine name'
  let searchPlaceholder = 'Medicine name, e.g. paracetamol'
  let searchResultsTitle = 'Medicine results'
  if (searchType === 'pharmacies') {
    searchFieldLabel = 'Pharmacy name or area'
    searchPlaceholder = 'Pharmacy name or area'
    searchResultsTitle = 'Pharmacy results'
  }

  let nearbyButtonLabel = 'Use my location'
  if (account?.latitude != null) {
    nearbyButtonLabel = 'Search near my default location'
  }
  if (nearbyStatus === 'loading') {
    nearbyButtonLabel = 'Finding nearby options...'
  }
  if (!accountLoaded) {
    nearbyButtonLabel = 'Loading account...'
  }

  let locationPrivacyMessage = 'Your browser asks permission first. Guest location is used for this search and is not saved to an account.'
  if (account?.latitude != null) {
    locationPrivacyMessage = 'Using the location you saved as Home during registration.'
  }

  let noticeTitle = 'We could not sign you out.'
  let noticeDescription = signOutMessage || 'Please try signing out again.'
  if (noticeType === 'cart') {
    noticeTitle = 'Sign in or register to add items to your cart.'
    noticeDescription = 'You can search as a guest. Create an account or sign in before adding medicines to your cart.'
  } else if (noticeType === 'cart-in-development') {
    noticeTitle = 'The cart is still being built.'
    noticeDescription = 'Your account is ready, but adding medicines to a cart and proceeding to payment are not available yet.'
  }

  // Checks whether this browser already has a signed-in customer session.
  useEffect(() => {
    getCurrentAccount()
      .then(setAccount)
      .catch(() => setAccount(null))
      .finally(() => setAccountLoaded(true))
  }, [])

  // Lets keyboard users close the mobile navigation with the Escape key.
  useEffect(() => {
    if (!isMobileMenuOpen) {
      return undefined
    }

    function closeMenuOnEscape(event) {
      if (event.key === 'Escape') {
        setIsMobileMenuOpen(false)
      }
    }

    window.addEventListener('keydown', closeMenuOnEscape)
    return () => window.removeEventListener('keydown', closeMenuOnEscape)
  }, [isMobileMenuOpen])

  // Sends the chosen medicine or pharmacy search to the public catalogue API.
  async function searchCatalogue(searchTypeToUse, searchTextToUse) {
    const searchTerm = searchTextToUse.trim()

    if (!searchTerm) {
      setSearchType(searchTypeToUse)
      setSearchResults([])
      setSearchMessage('Enter a medicine or pharmacy name to search.')
      return
    }

    setSearchType(searchTypeToUse)
    setIsSearching(true)
    setSearchMessage('')
    setSearchResults([])

    try {
      let results
      if (searchTypeToUse === 'medicines') {
        results = await searchMedicines(searchTerm)
      } else {
        results = await searchPharmacies(searchTerm)
      }

      setSearchResults(results)
      if (results.length === 0) {
        setSearchMessage('No matching results were found. Try another search.')
      } else {
        setSearchMessage('')
      }
    } catch (error) {
      setSearchResults([])
      setSearchMessage(error.message)
    } finally {
      setIsSearching(false)
    }
  }

  // Submits the search form using its currently selected category.
  async function handleSearch(event) {
    event.preventDefault()
    await searchCatalogue(searchType, searchQuery)
  }

  // Repeats the current search in the category selected from the results.
  async function searchWithCategory(nextType) {
    await searchCatalogue(nextType, searchQuery)
  }

  // Switches the search form between medicines and pharmacies.
  function changeSearchType(nextType) {
    setSearchType(nextType)
    setSearchResults([])
    setSearchMessage('')
  }

  // Scroll directly to a nearby result category from its sticky shortcut.
  function goToNearbyCategory(nextType) {
    setNearbyCategory(nextType)
    let headingId = 'nearby-pharmacies-title'
    if (nextType === 'medicines') {
      headingId = 'nearby-medicines-title'
    }

    const categoryHeading = document.getElementById(headingId)
    if (categoryHeading) {
      categoryHeading.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }

  // Loads nearby pharmacies and medicines for the supplied map coordinates.
  async function loadNearbyOptions(latitude, longitude) {
    try {
      const [pharmacies, medicines] = await Promise.all([
        findNearbyPharmacies(latitude, longitude),
        findNearbyMedicines(latitude, longitude),
      ])

      setNearbyPharmacies(pharmacies)
      setNearbyMedicines(medicines)
      const hasFartherResults = [...pharmacies, ...medicines]
        .some((item) => item.distanceMeters > 5000)
      const aNearbyListWasEmpty = pharmacies.length === 0 || medicines.length === 0

      if (hasFartherResults || aNearbyListWasEmpty) {
        setNearbyMessage('We checked up to 25 km for any list that had no results within 5 km.')
      }
      setNearbyStatus('success')
    } catch (error) {
      setNearbyStatus('error')
      setNearbyMessage(error.message)
    }
  }

  // Signed-in customers search from their saved default location.
  // Guests can still choose their current location for a one-time search.
  // Asks the browser for the visitor's location before searching nearby.
  function findOptionsNearMe() {
    if (account?.latitude != null && account?.longitude != null) {
      setNearbyStatus('loading')
      setNearbyMessage('')
      loadNearbyOptions(account.latitude, account.longitude)
      return
    }

    if (!navigator.geolocation) {
      setNearbyStatus('error')
      setNearbyMessage('Location search is not supported by this browser.')
      return
    }

    setNearbyStatus('loading')
    setNearbyMessage('')

    navigator.geolocation.getCurrentPosition(
      (position) => loadNearbyOptions(position.coords.latitude, position.coords.longitude),
      (error) => {
        setNearbyStatus('error')
        if (error.code === error.PERMISSION_DENIED) {
          setNearbyMessage('Location permission was not given. You can still search by name above.')
        } else {
          setNearbyMessage('We could not get your location. Please try again or search by name above.')
        }
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
    )
  }

  // Ends an existing customer session from the home page.
  async function signOut() {
    try {
      await logoutAccount()
      window.location.assign('/')
    } catch (error) {
      setSignOutMessage(error.message)
      setNoticeType('session-error')
    }
  }

  // Explains that adding medicines to a cart requires an account and is still being built.
  function showAddToCartNotice() {
    if (account) {
      setNoticeType('cart-in-development')
    } else {
      setNoticeType('cart')
    }
  }

  // Keep a selected quantity for each medicine at each pharmacy.
  function updateSelectedQuantity(item, requestedQuantity) {
    const itemKey = `${item.medicineId}-${item.pharmacyId}`
    const availableQuantity = Number(item.availableQuantity)
    const quantity = Number(requestedQuantity)
    const wholeNumberQuantity = Math.trunc(quantity || 1)
    const safeQuantity = Math.max(1, Math.min(availableQuantity, wholeNumberQuantity))

    setSelectedQuantities((currentQuantities) => ({
      ...currentQuantities,
      [itemKey]: safeQuantity,
    }))
  }

  // Use one as the starting quantity until the customer changes it.
  function getSelectedQuantity(item) {
    const itemKey = `${item.medicineId}-${item.pharmacyId}`
    const selectedQuantity = selectedQuantities[itemKey] || 1
    return Math.min(Number(item.availableQuantity), selectedQuantity)
  }

  return (
    <div className="site-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>

      <header className="site-header">
        <div className="header-inner">
          <a className="brand" href="#top" aria-label="MediFind home">
            <img src="/medifind-mark.svg" alt="" width="38" height="38" />
            <span>MediFind</span>
          </a>

          <nav
            className={isMobileMenuOpen ? 'main-nav is-open' : 'main-nav'}
            id="main-navigation"
            aria-label="Main navigation"
          >
            <a href="#what-we-do" onClick={() => setIsMobileMenuOpen(false)}>What we do</a>
            <a href="#how-it-works" onClick={() => setIsMobileMenuOpen(false)}>How it works</a>
            <div className="mobile-menu-account-actions">
              {account && (
                <>
                  <span className="header-greeting">Hi, {account.fullName.split(' ')[0]}</span>
                  <button className="header-signin" type="button" onClick={signOut}>Sign out</button>
                </>
              )}
              {!account && (
                <>
                  <a className="header-signin" href="/login">Sign in</a>
                  <a className="header-register" href="/register">Register</a>
                </>
              )}
            </div>
          </nav>

          <div className="header-actions">
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
            <div className="desktop-account-actions">
              {account && (
                <>
                  <span className="header-greeting">Hi, {account.fullName.split(' ')[0]}</span>
                  <button className="header-signin" type="button" onClick={signOut}>Sign out</button>
                </>
              )}
              {!account && (
                <>
                  <a className="header-signin" href="/login">Sign in</a>
                  <a className="header-register" href="/register">Register</a>
                </>
              )}
            </div>
            <button
              className="mobile-menu-toggle"
              type="button"
              aria-label={isMobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={isMobileMenuOpen}
              aria-controls="main-navigation"
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
            >
              <span className="hamburger-icon" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
            </button>
          </div>

        </div>
      </header>

      <main id="main-content">
        <section className="hero-section" id="top" aria-labelledby="hero-title">
          <div className="hero-inner">
            <div className="hero-copy">
              <p className="eyebrow"><span className="eyebrow-dot" aria-hidden="true" />Medicine access, designed for Ghana</p>
              <h1 id="hero-title">Find medicines and pharmacies in Ghana.</h1>
              <p className="hero-intro">
                Search as a guest and explore verified pharmacies. Sign in or create an account when you are ready to order.
              </p>

              <div className="guest-search">
                <p className="search-caption">Search freely. No account needed.</p>
                <div className="search-type-controls" aria-label="Choose what to search">
                  <button
                    className={getSearchTypeClass(searchType, 'medicines')}
                    type="button"
                    aria-pressed={searchType === 'medicines'}
                    onClick={() => changeSearchType('medicines')}
                  >
                    Medicines
                  </button>
                  <button
                    className={getSearchTypeClass(searchType, 'pharmacies')}
                    type="button"
                    aria-pressed={searchType === 'pharmacies'}
                    onClick={() => changeSearchType('pharmacies')}
                  >
                    Pharmacies
                  </button>
                </div>

                <form className="search-form" onSubmit={handleSearch}>
                  <label className="visually-hidden" htmlFor="catalog-search">
                    {searchFieldLabel}
                  </label>
                  <input
                    id="catalog-search"
                    type="search"
                    value={searchQuery}
                    onChange={(event) => setSearchQuery(event.target.value)}
                    placeholder={searchPlaceholder}
                  />
                  <button className="search-submit" type="submit" disabled={isSearching}>
                    {isSearching && 'Searching…'}
                    {!isSearching && 'Search'}
                  </button>
                </form>
                <p className="guest-search-note">An account is required to add medicines to your cart.</p>
              </div>
            </div>

            <div className="hero-visual">
              <div className="visual-topline">
                <span className="visual-kicker">A connected path to medicine</span>
                <span className="preview-status"><span aria-hidden="true" />In development</span>
              </div>

              <LocationIllustration />

              <div className="visual-caption">
                <p>From finding a medicine to following its delivery.</p>
                <span>A concept preview, not a live map</span>
              </div>
            </div>
          </div>
        </section>

        {(searchMessage || searchResults.length > 0 || isSearching) && (
          <section className="search-results-section" aria-labelledby="search-results-title" aria-live="polite">
            <div className="content-width">
              <div className="search-results-heading">
                <div>
                  <h2 id="search-results-title">{searchResultsTitle}</h2>
                  {searchQuery && <p>Matches for <strong>{searchQuery}</strong></p>}
                </div>
                {searchResults.length > 0 && (
                  <span className="search-results-count">{searchResults.length} found</span>
                )}
              </div>
              {(searchResults.length > 0 || isSearching || (searchMessage && searchQuery.trim())) && (
                <SearchCategoryTabs
                  selectedType={searchType}
                  onSelect={searchWithCategory}
                  isBusy={isSearching}
                />
              )}
              {searchMessage && <p className="search-feedback" role="status">{searchMessage}</p>}
              {isSearching && <p className="search-feedback" role="status">Searching the selected catalogue...</p>}

              {searchType === 'medicines' && searchResults.length > 0 && (
                <div className="search-results-panel">
                  <header className="search-panel-heading">
                    <h3>Medicine availability</h3>
                    <p>Stock and pharmacy details for each match</p>
                  </header>
                  <div className="medicine-list">
                    {searchResults.map((item) => (
                      <article className="medicine-list-row" key={`${item.medicineId}-${item.pharmacyId}`}>
                        <div className="medicine-list-information">
                          <div className="medicine-list-title-row">
                            <h4>{item.brandName}{item.strength && ` · ${item.strength}`}</h4>
                            {item.prescriptionRequired && <span className="prescription-badge">Prescription</span>}
                          </div>
                          {item.genericName && <p className="medicine-generic-name">{item.genericName}</p>}
                          <p className="medicine-pharmacy-name">{item.pharmacyName}</p>
                          <p className="medicine-generic-name">{item.pharmacyAddress}</p>
                          <div className="medicine-stock-line">
                            <span className="medicine-stock-number">{item.availableQuantity}</span>
                            <span>available</span>
                          </div>
                        </div>
                        <div className="medicine-list-actions">
                          <PharmacyNavigationLink
                            pharmacyName={item.pharmacyName}
                            latitude={item.latitude}
                            longitude={item.longitude}
                            compact
                          />
                          <label className="quantity-control">
                            <span>Quantity</span>
                            <input
                              type="number"
                              min="1"
                              max={item.availableQuantity}
                              step="1"
                              value={getSelectedQuantity(item)}
                              aria-label={`Quantity of ${item.brandName} from ${item.pharmacyName}`}
                              onChange={(event) => updateSelectedQuantity(item, event.target.value)}
                            />
                          </label>
                          <button className="small-add-to-cart-button" type="button" onClick={showAddToCartNotice}>
                            Add to cart
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              )}

              {searchType === 'pharmacies' && searchResults.length > 0 && (
                <div className="search-results-panel">
                  <header className="search-panel-heading">
                    <h3>Verified pharmacies</h3>
                    <p>Open status and directions for each match</p>
                  </header>
                  <div className="pharmacy-list">
                    {searchResults.map((pharmacy) => (
                      <article className="pharmacy-list-row" key={pharmacy.pharmacyId}>
                        <span className="pharmacy-list-marker" aria-hidden="true" />
                        <div className="pharmacy-list-details">
                          <h4>{pharmacy.name}</h4>
                          <p>{pharmacy.address}</p>
                          <div className="pharmacy-list-meta">
                            <span className={getOpenStatusClass(pharmacy.open)}>
                              {pharmacy.open && 'Open'}
                              {!pharmacy.open && 'Currently closed'}
                            </span>
                          </div>
                        </div>
                        <div className="pharmacy-list-action">
                          <PharmacyNavigationLink
                            pharmacyName={pharmacy.name}
                            latitude={pharmacy.latitude}
                            longitude={pharmacy.longitude}
                            compact
                          />
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>
        )}

        <section className="nearby-section" aria-labelledby="nearby-title">
          <div className="content-width">
            <div className="nearby-heading">
              <div>
                <h2 id="nearby-title">Medicines and pharmacies nearby</h2>
                <p>Find verified pharmacies and available medicines near your saved location. If nothing is found within 5 km, we search up to 25 km.</p>
              </div>
              <button className="nearby-button" type="button" onClick={findOptionsNearMe}
                disabled={nearbyStatus === 'loading' || !accountLoaded}>
                {nearbyButtonLabel}
              </button>
            </div>

            <p className="location-privacy-note">
              {locationPrivacyMessage}
            </p>
            {nearbyMessage && <p className="nearby-feedback" role="status">{nearbyMessage}</p>}

            {nearbyStatus === 'success' && (
              <div className="nearby-results-container">
                <SearchCategoryTabs
                  selectedType={nearbyCategory}
                  onSelect={goToNearbyCategory}
                  medicineCount={nearbyMedicines.length}
                  pharmacyCount={nearbyPharmacies.length}
                />
                <div className="nearby-results-layout">
                <section className="nearby-directory" aria-labelledby="nearby-pharmacies-title">
                  <header className="nearby-list-heading">
                    <div>
                      <h3 id="nearby-pharmacies-title">Pharmacies</h3>
                      <p>Verified locations around you</p>
                    </div>
                    <span className="nearby-result-count">{nearbyPharmacies.length} found</span>
                  </header>
                  {nearbyPharmacies.length === 0 && (
                    <p className="nearby-empty">No verified pharmacies were found within 25 km. Try again from another location.</p>
                  )}
                  {nearbyPharmacies.length > 0 && (
                    <div className="pharmacy-list">
                      {nearbyPharmacies.map((pharmacy) => (
                        <article className="pharmacy-list-row" key={pharmacy.pharmacyId}>
                          <span className="pharmacy-list-marker" aria-hidden="true" />
                          <div className="pharmacy-list-details">
                            <h4>{pharmacy.name}</h4>
                            <p>{pharmacy.address}</p>
                            <div className="pharmacy-list-meta">
                              <span className={getOpenStatusClass(pharmacy.open)}>
                                {pharmacy.open && 'Open'}
                                {!pharmacy.open && 'Closed'}
                              </span>
                              <span>{(pharmacy.distanceMeters / 1000).toFixed(1)} km away</span>
                            </div>
                          </div>
                          <div className="pharmacy-list-action">
                            <PharmacyNavigationLink
                              pharmacyName={pharmacy.name}
                              latitude={pharmacy.latitude}
                              longitude={pharmacy.longitude}
                              compact
                            />
                          </div>
                        </article>
                      ))}
                    </div>
                  )}
                </section>

                <section className="nearby-medicine-panel" aria-labelledby="nearby-medicines-title">
                  <header className="nearby-list-heading">
                    <div>
                      <h3 id="nearby-medicines-title">Medicines in stock</h3>
                      <p>Available at verified pharmacies nearby</p>
                    </div>
                    <span className="nearby-result-count">{nearbyMedicines.length} found</span>
                  </header>
                  {nearbyMedicines.length === 0 && (
                    <p className="nearby-empty">No available medicines were found within 25 km. Try again from another location.</p>
                  )}
                  {nearbyMedicines.length > 0 && (
                    <div className="medicine-list">
                      {nearbyMedicines.map((item) => (
                        <article className="medicine-list-row" key={`${item.medicineId}-${item.pharmacyId}`}>
                          <div className="medicine-list-information">
                            <div className="medicine-list-title-row">
                              <h4>{item.brandName}{item.strength && ` · ${item.strength}`}</h4>
                              {item.prescriptionRequired && <span className="prescription-badge">Prescription</span>}
                            </div>
                            {item.genericName && <p className="medicine-generic-name">{item.genericName}</p>}
                            <p className="medicine-pharmacy-name">{item.pharmacyName}</p>
                            <div className="medicine-stock-line">
                              <span className="medicine-stock-number">{item.availableQuantity}</span>
                              <span>available</span>
                              <span aria-hidden="true">·</span>
                              <span>{(item.distanceMeters / 1000).toFixed(1)} km away</span>
                            </div>
                          </div>
                          <div className="medicine-list-actions">
                            <PharmacyNavigationLink
                              pharmacyName={item.pharmacyName}
                              latitude={item.latitude}
                              longitude={item.longitude}
                              compact
                            />
                            <label className="quantity-control">
                              <span>Quantity</span>
                              <input
                                type="number"
                                min="1"
                                max={item.availableQuantity}
                                step="1"
                                value={getSelectedQuantity(item)}
                                aria-label={`Quantity of ${item.brandName} from ${item.pharmacyName}`}
                                onChange={(event) => updateSelectedQuantity(item, event.target.value)}
                              />
                            </label>
                            <button className="small-add-to-cart-button" type="button" onClick={showAddToCartNotice}>
                              Add to cart
                            </button>
                          </div>
                        </article>
                      ))}
                    </div>
                  )}
                </section>
                </div>
              </div>
            )}

            <NearbyMapPreview />
          </div>
        </section>

        <section className="what-section" id="what-we-do" aria-labelledby="what-title">
          <div className="content-width">
            <div className="section-heading">
              <p className="eyebrow">One connected service</p>
              <h2 id="what-title">A little less searching. A little more certainty.</h2>
              <p>MediFind is designed to make the steps between needing medicine and receiving it easier to follow.</p>
            </div>

            <div className="feature-list">
              <article className="feature-item">
                <div className="feature-icon"><PharmacyIcon /></div>
                <h3>Find medicines and pharmacies</h3>
                <p>Explore medicine information and pharmacy options near the area you choose.</p>
              </article>
              <article className="feature-item">
                <div className="feature-icon"><PrescriptionIcon /></div>
                <h3>Get prescription support</h3>
                <p>For medicines that need a prescription, include it with your order for pharmacy review.</p>
              </article>
              <article className="feature-item">
                <div className="feature-icon"><DeliveryIcon /></div>
                <h3>Follow your delivery</h3>
                <p>Keep order and delivery updates together, from the pharmacy to your door.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="how-section" id="how-it-works" aria-labelledby="how-title">
          <div className="content-width how-layout">
            <div className="section-heading how-heading">
              <p className="eyebrow">The journey</p>
              <h2 id="how-title">Three steps, one easier experience.</h2>
              <p>These are the steps MediFind is being built to bring together.</p>
            </div>

            <div className="steps-list">
              <article className="step-item">
                <span className="step-number">01</span>
                <div>
                  <h3>Search in your area</h3>
                  <p>Look for a medicine and choose an area or GhanaPost GPS address.</p>
                </div>
              </article>
              <article className="step-item">
                <span className="step-number">02</span>
                <div>
                  <h3>Choose a pharmacy</h3>
                  <p>Review pharmacy details and follow prescription steps when needed.</p>
                </div>
              </article>
              <article className="step-item">
                <span className="step-number">03</span>
                <div>
                  <h3>Receive delivery updates</h3>
                  <p>Keep track of your order as it moves from the pharmacy to you.</p>
                </div>
              </article>
            </div>
          </div>
        </section>

        <section className="privacy-section" aria-labelledby="privacy-title">
          <div className="privacy-inner">
            <div className="privacy-icon"><ShieldIcon /></div>
            <div>
              <p className="eyebrow">Built with care</p>
              <h2 id="privacy-title">Health details deserve care.</h2>
              <p>
                Search terms are sent to MediFind to find matching catalogue entries. You do not need an account to search, and this page does not upload prescription files.
              </p>
            </div>
            <a className="privacy-action" href="#top">Back to the beginning</a>
          </div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <a className="brand footer-brand" href="#top" aria-label="MediFind home">
            <img src="/medifind-mark.svg" alt="" width="32" height="32" />
            <span>MediFind</span>
          </a>
          <p>Medicine discovery and delivery for Ghana.</p>
          <a href="#what-we-do">What we do</a>
        </div>
        <div className="footer-note">MediFind is in development. Accounts, ordering, and delivery workflows are not live yet.</div>
      </footer>

      {noticeType && (
        <div className="account-notice-backdrop" role="presentation" onMouseDown={() => setNoticeType('')}>
          <section
            className="account-notice"
            role="dialog"
            aria-modal="true"
            aria-labelledby="account-notice-title"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <p className="eyebrow">{noticeType === 'cart' && 'Account needed'}</p>
            {noticeType !== 'cart' && <p className="eyebrow">MediFind update</p>}
            <h2 id="account-notice-title">
              {noticeTitle}
            </h2>
            <p>{noticeDescription}</p>
            {noticeType === 'cart' && <div className="notice-links"><a href="/login">Sign in</a><a href="/register">Register</a></div>}
            <button className="action-button" type="button" onClick={() => setNoticeType('')}>Got it</button>
          </section>
        </div>
      )}
    </div>
  )
}

export default LandingPage
