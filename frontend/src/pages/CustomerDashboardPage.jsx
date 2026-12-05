import { useEffect, useState } from 'react'
import ThemeToggle from '../components/ThemeToggle.jsx'
import SearchCategoryTabs from '../components/SearchCategoryTabs.jsx'
import {
  addCustomerCartItem,
  addCustomerReminder,
  findNearbyMedicines,
  findNearbyPharmacies,
  getCurrentAccount,
  getCustomerCart,
  getCustomerNotifications,
  getCustomerOrders,
  getCustomerPrescriptions,
  getCustomerReminders,
  logoutAccount,
  markAllCustomerNotificationsAsRead,
  markCustomerNotificationAsRead,
  openGoogleMapsDirections,
  removeCustomerCartItem,
  removeCustomerReminder,
  searchMedicines,
  searchPharmacies,
  updateCustomerCartItem,
} from '../api.js'

const dashboardSections = [
  { id: 'overview', label: 'Overview', mobileLabel: 'Home', icon: 'home' },
  { id: 'discover', label: 'Find medicine', mobileLabel: 'Search', icon: 'search' },
  { id: 'cart', label: 'Cart', mobileLabel: 'Cart', icon: 'cart' },
  { id: 'prescriptions', label: 'Prescriptions', mobileLabel: 'Rx', icon: 'prescription' },
  { id: 'orders', label: 'Orders', mobileLabel: 'Orders', icon: 'orders' },
  { id: 'reminders', label: 'Reminders', mobileLabel: 'Doses', icon: 'reminders' },
  { id: 'notifications', label: 'Notifications', mobileLabel: 'Alerts', icon: 'notifications' },
]

// Draws a small navigation symbol for the selected dashboard section.
function CustomerSectionIcon({ name }) {
  let iconShape = <path d="M3 10.5 12 3l9 7.5M5.5 9v11h13V9M9 20v-6h6v6" />

  if (name === 'search') {
    iconShape = <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 5 5" /></>
  }
  if (name === 'cart') {
    iconShape = <><path d="M3 4h2l2.2 11.2a2 2 0 0 0 2 1.6h8.5a2 2 0 0 0 1.9-1.4L21 8H6" /><circle cx="10" cy="20" r="1" /><circle cx="18" cy="20" r="1" /></>
  }
  if (name === 'prescription') {
    iconShape = <><path d="M7 3h7l5 5v13H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" /><path d="M14 3v5h5M8 14h8M12 10v8" /></>
  }
  if (name === 'orders') {
    iconShape = <><path d="M5 4h14v17H5zM8 8h8M8 12h8M8 16h5" /><path d="M9 2h6" /></>
  }
  if (name === 'reminders') {
    iconShape = <><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></>
  }
  if (name === 'notifications') {
    iconShape = <><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /><circle cx="19" cy="5" r="3" fill="currentColor" stroke="none" /></>
  }

  return (
    <svg
      className="customer-nav-icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {iconShape}
    </svg>
  )
}

// Adds a stable key that React uses to tell cart rows apart.
function addCartKeys(cartItems) {
  return cartItems.map((item) => ({
    ...item,
    key: `${item.medicineId}-${item.pharmacyId}`,
  }))
}

// Returns today's date in the YYYY-MM-DD format used by date inputs.
function getTodaysDateForInput() {
  const today = new Date()
  const year = today.getFullYear()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

// Displays a database date in the customer's local date format without shifting a day.
function formatCustomerDate(dateValue) {
  const date = new Date(`${dateValue}T00:00:00`)
  return date.toLocaleDateString()
}

// Displays when the backend scheduled the in-app notification to appear.
function formatNotificationDateTime(dateTimeValue) {
  const dateTime = new Date(dateTimeValue)
  return dateTime.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })
}

// Displays all saved daily reminder times in one easy-to-read line.
function describeReminderTimes(reminder) {
  const readableTimes = reminder.reminderTimes.map((time) => time.slice(0, 5))
  return `${reminder.reminderType} at ${readableTimes.join(', ')}`
}

// Shows pharmacy search results with their current opening status and map link.
function PharmacyResults({ pharmacies }) {
  return (
    <div className="customer-pharmacy-list">
      {pharmacies.map((pharmacy) => {
        let openingStatus = 'Currently closed'
        if (pharmacy.open) {
          openingStatus = 'Open'
        }

        let proximityMessage = ''
        if (pharmacy.distanceMeters != null) {
          const distanceKilometers = (pharmacy.distanceMeters / 1000).toFixed(1)
          proximityMessage = `${distanceKilometers} km away`
        }

        return (
          <article className="customer-pharmacy-row" key={pharmacy.pharmacyId}>
            <div>
              <h3>{pharmacy.name}</h3>
              <p>{pharmacy.address}</p>
              <span className="customer-open-status">{openingStatus}</span>
              {proximityMessage && <p>{proximityMessage}</p>}
            </div>
            <button
              className="customer-outline-button"
              type="button"
              onClick={() => openGoogleMapsDirections(pharmacy.latitude, pharmacy.longitude)}
              aria-label={`Get directions to ${pharmacy.name}`}
            >
              Navigate
            </button>
          </article>
        )
      })}
    </div>
  )
}

// Shows the correct reusable result panel for the chosen search type.
function DashboardSearchResults({
  searchType,
  results,
  quantities,
  onQuantityChange,
  onAddToCart,
  onSearchTypeChange,
  isSearching,
}) {
  let resultsTitle = 'Medicine availability'
  let resultsDescription = 'Stock and pharmacy details. Prices appear at payment.'
  if (searchType === 'pharmacies') {
    resultsTitle = 'Verified pharmacies'
    resultsDescription = 'Pharmacies approved for customer discovery.'
  }

  return (
    <section className="customer-search-results" aria-label="Catalogue search results">
      <SearchCategoryTabs
        selectedType={searchType}
        onSelect={onSearchTypeChange}
        isBusy={isSearching}
      />
      <div className="customer-search-result-heading">
        <div>
          <h2>{resultsTitle}</h2>
          <p>{resultsDescription}</p>
        </div>
        <span>{results.length} found</span>
      </div>
      {isSearching && <p className="customer-nearby-empty">Searching the selected catalogue...</p>}
      {searchType === 'medicines' && results.length > 0 && (
        <MedicineResults
          items={results}
          quantities={quantities}
          onQuantityChange={onQuantityChange}
          onAddToCart={onAddToCart}
        />
      )}
      {searchType === 'pharmacies' && results.length > 0 && <PharmacyResults pharmacies={results} />}
    </section>
  )
}

// Provides the search fields shared by the overview and discovery section.
function DashboardSearchForm({
  searchType,
  searchText,
  isSearching,
  onSearchTypeChange,
  onSearchTextChange,
  onSubmit,
  inputId,
}) {
  let searchButtonLabel = 'Search'
  if (isSearching) {
    searchButtonLabel = 'Searching...'
  }

  return (
    <form className="customer-search-box" onSubmit={onSubmit}>
      <label htmlFor={inputId}>What medicine or pharmacy are you looking for?</label>
      <div className="customer-search-controls">
        <select
          value={searchType}
          onChange={(event) => onSearchTypeChange(event.target.value)}
          aria-label="Search medicines or pharmacies"
        >
          <option value="medicines">Medicines</option>
          <option value="pharmacies">Pharmacies</option>
        </select>
        <input
          id={inputId}
          type="search"
          value={searchText}
          onChange={(event) => onSearchTextChange(event.target.value)}
          placeholder="Type a name or active ingredient"
        />
        <button className="customer-primary-button" type="submit" disabled={isSearching}>
          {searchButtonLabel}
        </button>
      </div>
    </form>
  )
}

// Shows the medicines found by search or nearby discovery.
function MedicineResults({ items, quantities, onQuantityChange, onAddToCart }) {
  if (items.length === 0) {
    return <p className="customer-empty-state">No matching medicines to show yet.</p>
  }

  return (
    <div className="customer-medicine-list">
      {items.map((medicine) => {
        const medicineKey = `${medicine.medicineId}-${medicine.pharmacyId}`
        let selectedQuantity = quantities[medicineKey]
        if (!selectedQuantity) {
          selectedQuantity = 1
        }

        return (
          <article className="customer-medicine-row" key={medicineKey}>
            <div className="customer-medicine-information">
              <div className="customer-medicine-title">
                <h3>{medicine.brandName}{medicine.strength && ` · ${medicine.strength}`}</h3>
                {medicine.prescriptionRequired && <span className="customer-prescription-tag">Prescription</span>}
              </div>
              {medicine.genericName && <p>{medicine.genericName}</p>}
              <p className="customer-medicine-pharmacy">{medicine.pharmacyName}</p>
              <div className="customer-stock-line">
                <strong>{medicine.availableQuantity}</strong>
                <span>available</span>
                {medicine.distanceMeters != null && <span>{(medicine.distanceMeters / 1000).toFixed(1)} km away</span>}
              </div>
            </div>

            <div className="customer-medicine-actions">
              <button
                className="customer-outline-button"
                type="button"
                onClick={() => openGoogleMapsDirections(medicine.latitude, medicine.longitude)}
                aria-label={`Get directions to ${medicine.pharmacyName}`}
              >
                Navigate
              </button>
              <label className="customer-quantity-control">
                <span>Quantity</span>
                <input
                  type="number"
                  min="1"
                  max={medicine.availableQuantity}
                  step="1"
                  value={selectedQuantity}
                  aria-label={`Quantity of ${medicine.brandName} from ${medicine.pharmacyName}`}
                  onChange={(event) => onQuantityChange(medicine, event.target.value)}
                />
              </label>
              <button className="customer-primary-button" type="button" onClick={() => onAddToCart(medicine)}>
                Add to cart
              </button>
            </div>
          </article>
        )
      })}
    </div>
  )
}

// Shows the customer workspace and connects discovery to the existing catalogue API.
export default function CustomerDashboardPage({ theme, onToggleTheme }) {
  const [account, setAccount] = useState(null)
  const [accountMessage, setAccountMessage] = useState('Loading your account...')
  const [activeSection, setActiveSection] = useState('overview')
  const [searchType, setSearchType] = useState('medicines')
  const [searchText, setSearchText] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchMessage, setSearchMessage] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [nearbyCategory, setNearbyCategory] = useState('medicines')
  const [nearbyMedicines, setNearbyMedicines] = useState([])
  const [nearbyPharmacies, setNearbyPharmacies] = useState([])
  const [nearbyMessage, setNearbyMessage] = useState('')
  const [isLoadingNearby, setIsLoadingNearby] = useState(false)
  const [nearbySearchComplete, setNearbySearchComplete] = useState(false)
  const [selectedQuantities, setSelectedQuantities] = useState({})
  const [cartItems, setCartItems] = useState([])
  const [cartMessage, setCartMessage] = useState('')
  const [cartMessageTone, setCartMessageTone] = useState('info')
  const [orders, setOrders] = useState([])
  const [prescriptions, setPrescriptions] = useState([])
  const [prescriptionFileName, setPrescriptionFileName] = useState('')
  const [reminders, setReminders] = useState([])
  const [notifications, setNotifications] = useState([])
  const [unreadNotificationCount, setUnreadNotificationCount] = useState(0)
  const [reminderName, setReminderName] = useState('')
  const [reminderType, setReminderType] = useState('Dose')
  const [reminderTimes, setReminderTimes] = useState([''])
  const [reminderStartDate, setReminderStartDate] = useState(getTodaysDateForInput)
  const [reminderEndDate, setReminderEndDate] = useState('')
  const [isSigningOut, setIsSigningOut] = useState(false)
  const [pageMessage, setPageMessage] = useState('')

  // Remove cart feedback after four seconds so it does not stay in the header.
  useEffect(() => {
    if (!cartMessage) {
      return
    }

    const messageTimer = window.setTimeout(() => {
      setCartMessage('')
    }, 4000)

    return () => {
      window.clearTimeout(messageTimer)
    }
  }, [cartMessage])

  let firstName = 'there'
  if (account && account.fullName) {
    firstName = account.fullName.split(' ')[0]
  }

  let activeSectionLabel = 'Overview'
  for (const section of dashboardSections) {
    if (section.id === activeSection) {
      activeSectionLabel = section.label
    }
  }

  let customerTopbarClassName = 'customer-topbar'
  if (cartMessage && activeSection !== 'cart') {
    customerTopbarClassName += ' has-cart-feedback'
  }

  let cartItemCount = 0
  for (const item of cartItems) {
    cartItemCount += item.quantity
  }

  let signOutButtonLabel = 'Sign out'
  if (isSigningOut) {
    signOutButtonLabel = 'Signing out...'
  }

  let nearbyButtonLabel = 'Find nearby'
  if (isLoadingNearby) {
    nearbyButtonLabel = 'Searching...'
  }

  let accountDisplayName = 'Your account'
  if (account) {
    accountDisplayName = account.fullName
  }

  // Check the server session before showing private customer information.
  useEffect(() => {
    let isPageOpen = true

    getCurrentAccount()
      .then(async (currentAccount) => {
        if (!isPageOpen) return
        if (!currentAccount) {
          window.location.replace('/login')
          return
        }
        setAccount(currentAccount)
        setAccountMessage('')

        // Load private dashboard data only after the API confirms the customer's session.
        try {
          const dashboardData = await Promise.all([
            getCustomerCart(),
            getCustomerReminders(),
            getCustomerOrders(),
            getCustomerPrescriptions(),
            getCustomerNotifications(),
          ])
          if (!isPageOpen) return
          setCartItems(addCartKeys(dashboardData[0]))
          setReminders(dashboardData[1])
          setOrders(dashboardData[2])
          setPrescriptions(dashboardData[3])
          setNotifications(dashboardData[4].notifications)
          setUnreadNotificationCount(dashboardData[4].unreadCount)
        } catch (error) {
          if (isPageOpen) {
            setPageMessage(error.message)
          }
        }
      })
      .catch(() => {
        if (isPageOpen) {
          setAccountMessage('We could not check your sign-in session. Check that the backend and database are running, then refresh.')
        }
      })

    return () => {
      isPageOpen = false
    }
  }, [])

  // Check for new in-app reminders every minute while the signed-in dashboard is open.
  useEffect(() => {
    if (!account) {
      return undefined
    }

    let dashboardIsOpen = true
    const refreshNotifications = async () => {
      try {
        const inbox = await getCustomerNotifications()
        if (dashboardIsOpen) {
          setNotifications(inbox.notifications)
          setUnreadNotificationCount(inbox.unreadCount)
        }
      } catch (error) {
        // Keep the dashboard usable if a temporary refresh request fails.
      }
    }

    const refreshTimer = window.setInterval(refreshNotifications, 60000)
    return () => {
      dashboardIsOpen = false
      window.clearInterval(refreshTimer)
    }
  }, [account])

  // Search the chosen catalogue using the customer's current search text.
  async function searchCatalogue(searchTypeToUse, searchTextToUse) {
    const searchTerm = searchTextToUse.trim()
    if (!searchTerm) {
      setSearchType(searchTypeToUse)
      setSearchMessage('Enter a medicine or pharmacy name to search.')
      setSearchResults([])
      return
    }

    setSearchType(searchTypeToUse)
    setIsSearching(true)
    setSearchMessage('')
    setSearchResults([])
    try {
      let results = []
      if (searchTypeToUse === 'medicines') {
        results = await searchMedicines(searchTerm)
      }
      if (searchTypeToUse === 'pharmacies') {
        results = await searchPharmacies(searchTerm)
      }
      setSearchResults(results)
      if (results.length === 0) {
        setSearchMessage('No matches found. Try another name or spelling.')
      }
    } catch (error) {
      setSearchMessage(error.message)
    } finally {
      setIsSearching(false)
    }
  }

  // Submit the search form with its currently selected result type.
  async function handleSearch(event) {
    event.preventDefault()
    await searchCatalogue(searchType, searchText)
  }

  // Re-run the current search for the category selected in the sticky result tabs.
  async function searchWithCategory(searchTypeToUse) {
    await searchCatalogue(searchTypeToUse, searchText)
  }

  // Look for medicines near the customer's saved Home coordinates.
  async function loadNearbyMedicines() {
    if (!account || account.latitude == null || account.longitude == null) {
      setNearbyMessage('Your account has no saved Home location. Update your address before searching nearby.')
      return
    }

    setIsLoadingNearby(true)
    setNearbySearchComplete(false)
    setNearbyMessage('')
    try {
      const nearbyResults = await Promise.all([
        findNearbyMedicines(account.latitude, account.longitude),
        findNearbyPharmacies(account.latitude, account.longitude),
      ])
      const medicineResults = nearbyResults[0]
      const pharmacyResults = nearbyResults[1]
      setNearbyMedicines(medicineResults)
      setNearbyPharmacies(pharmacyResults)
      setNearbySearchComplete(true)
      if (medicineResults.length === 0 && pharmacyResults.length === 0) {
        setNearbyMessage('No verified pharmacies or available medicines were found within 25 km.')
      }
    } catch (error) {
      setNearbySearchComplete(true)
      setNearbyMessage(error.message)
    } finally {
      setIsLoadingNearby(false)
    }
  }

  // Keep a whole-number quantity between one and the current stock count.
  function updateSelectedQuantity(medicine, requestedQuantity) {
    const medicineKey = `${medicine.medicineId}-${medicine.pharmacyId}`
    const availableQuantity = Number(medicine.availableQuantity)
    const enteredQuantity = Number(requestedQuantity)
    const wholeQuantity = Math.trunc(enteredQuantity || 1)
    const safeQuantity = Math.max(1, Math.min(availableQuantity, wholeQuantity))

    setSelectedQuantities((currentQuantities) => ({
      ...currentQuantities,
      [medicineKey]: safeQuantity,
    }))
  }

  // Save a selected medicine in the signed-in customer's database cart.
  async function addMedicineToCart(medicine) {
    const medicineKey = `${medicine.medicineId}-${medicine.pharmacyId}`
    let quantityToAdd = selectedQuantities[medicineKey]
    if (!quantityToAdd) {
      quantityToAdd = 1
    }

    setCartMessageTone('info')
    setCartMessage('Adding this item to your cart...')
    try {
      const savedItem = await addCustomerCartItem({
        medicineId: medicine.medicineId,
        pharmacyId: medicine.pharmacyId,
        quantity: quantityToAdd,
      })
      const itemForPage = addCartKeys([savedItem])[0]
      setCartItems((currentItems) => {
        let itemAlreadyInCart = false
        const updatedItems = currentItems.map((cartItem) => {
          if (cartItem.key === medicineKey) {
            itemAlreadyInCart = true
            return itemForPage
          }
          return cartItem
        })
        if (itemAlreadyInCart) {
          return updatedItems
        }
        return [...updatedItems, itemForPage]
      })
      setCartMessageTone('success')
      setCartMessage('Added to your cart. Prices will be shown when you proceed to payment.')
    } catch (error) {
      setCartMessageTone('error')
      setCartMessage(error.message)
    }
  }

  // Show the requested cart quantity while keeping it inside the displayed stock amount.
  function updateCartQuantity(medicineKey, requestedQuantity) {
    const enteredQuantity = Number(requestedQuantity)
    const wholeQuantity = Math.trunc(enteredQuantity || 1)
    const nextCartItems = cartItems.map((cartItem) => {
      if (cartItem.key === medicineKey) {
        const safeQuantity = Math.max(1, Math.min(Number(cartItem.availableQuantity), wholeQuantity))
        return { ...cartItem, quantity: safeQuantity }
      }
      return cartItem
    })
    setCartItems(nextCartItems)
  }

  // Save an edited quantity after the customer leaves the quantity field.
  async function saveCartQuantity(cartItem) {
    try {
      const savedItem = await updateCustomerCartItem(cartItem.inventoryId, cartItem.quantity)
      const itemForPage = addCartKeys([savedItem])[0]
      setCartItems((currentItems) => currentItems.map((item) => {
        if (item.key === cartItem.key) {
          return itemForPage
        }
        return item
      }))
      setCartMessageTone('success')
      setCartMessage('Cart quantity saved.')
    } catch (error) {
      setCartMessageTone('error')
      setCartMessage(error.message)
      const latestCart = await getCustomerCart().catch(() => [])
      setCartItems(addCartKeys(latestCart))
    }
  }

  // Remove a cart item from the database before removing it from the page.
  async function removeCartItem(cartItem) {
    try {
      await removeCustomerCartItem(cartItem.inventoryId)
      setCartItems((currentItems) => currentItems.filter((item) => item.key !== cartItem.key))
      setCartMessageTone('success')
      setCartMessage('Removed from your cart.')
    } catch (error) {
      setCartMessageTone('error')
      setCartMessage(error.message)
    }
  }

  // Keep the chosen file name visible, but do not pretend it was uploaded.
  function handlePrescriptionFile(event) {
    const selectedFile = event.target.files[0]
    if (selectedFile) {
      setPrescriptionFileName(selectedFile.name)
    }
  }

  // Save the reminder details to PostgreSQL. Sending an alert is a separate feature.
  async function addReminder(event) {
    event.preventDefault()
    const name = reminderName.trim()
    let hasEmptyTime = false
    for (const reminderTime of reminderTimes) {
      if (!reminderTime) {
        hasEmptyTime = true
      }
    }
    if (!name || hasEmptyTime || !reminderStartDate) {
      return
    }

    let endDateToSave = reminderEndDate
    if (!endDateToSave) {
      endDateToSave = null
    }

    try {
      const savedReminder = await addCustomerReminder({
        medicineName: name,
        reminderType,
        reminderTimes,
        reminderStartDate,
        reminderEndDate: endDateToSave,
      })
      setReminders((currentReminders) => [savedReminder, ...currentReminders])
      setReminderName('')
      setReminderType('Dose')
      setReminderTimes([''])
      setReminderStartDate(getTodaysDateForInput())
      setReminderEndDate('')
    } catch (error) {
      setPageMessage(error.message)
    }
  }

  // Adds another time field for a medicine taken more than once a day.
  function addReminderTimeField() {
    setReminderTimes((currentTimes) => [...currentTimes, ''])
  }

  // Changes one of the selected times without changing the other times.
  function changeReminderTime(indexToChange, newTime) {
    setReminderTimes((currentTimes) => currentTimes.map((time, index) => {
      if (index === indexToChange) {
        return newTime
      }
      return time
    }))
  }

  // Removes a time field while keeping at least one time for the reminder.
  function removeReminderTime(indexToRemove) {
    setReminderTimes((currentTimes) => currentTimes.filter((time, index) => index !== indexToRemove))
  }

  // Deletes a reminder from the database and then removes it from the screen.
  async function deleteReminder(reminderId) {
    try {
      await removeCustomerReminder(reminderId)
      setReminders((currentReminders) => currentReminders.filter((reminder) => reminder.id !== reminderId))
    } catch (error) {
      setPageMessage(error.message)
    }
  }

  // Save the read status before updating the notification shown on this page.
  async function markNotificationRead(notification) {
    if (notification.readAt) {
      return
    }

    try {
      await markCustomerNotificationAsRead(notification.id)
      const readTime = new Date().toISOString()
      setNotifications((currentNotifications) => currentNotifications.map((savedNotification) => {
        if (savedNotification.id === notification.id) {
          return { ...savedNotification, readAt: readTime }
        }
        return savedNotification
      }))
      setUnreadNotificationCount((currentCount) => Math.max(0, currentCount - 1))
    } catch (error) {
      setPageMessage(error.message)
    }
  }

  // Save the read status for every unread notification belonging to this customer.
  async function markAllNotificationsRead() {
    try {
      await markAllCustomerNotificationsAsRead()
      const readTime = new Date().toISOString()
      setNotifications((currentNotifications) => currentNotifications.map((notification) => {
        if (notification.readAt) {
          return notification
        }
        return { ...notification, readAt: readTime }
      }))
      setUnreadNotificationCount(0)
    } catch (error) {
      setPageMessage(error.message)
    }
  }

  // End the server session before leaving the customer area.
  async function signOut() {
    setIsSigningOut(true)
    setPageMessage('')
    try {
      await logoutAccount()
      window.location.replace('/')
    } catch (error) {
      setPageMessage(error.message)
      setIsSigningOut(false)
    }
  }

  function showSection(sectionId) {
    setActiveSection(sectionId)
    setPageMessage('')
  }

  // Forget results from the previous search type before showing a new type.
  function changeSearchType(nextSearchType) {
    setSearchType(nextSearchType)
    setSearchResults([])
    setSearchMessage('')
  }

  return (
    <div className="customer-dashboard">
      <aside className="customer-sidebar" aria-label="Customer dashboard">
        <a className="customer-brand" href="/" aria-label="MediFind home">
          <img src="/medifind-mark.svg" alt="" width="38" height="38" />
          <span>MediFind</span>
        </a>

        <p className="customer-sidebar-label">Your care</p>
        <nav className="customer-navigation" aria-label="Customer sections">
          {dashboardSections.map((section) => {
            let buttonClass = 'customer-nav-button'
            if (activeSection === section.id) {
              buttonClass = 'customer-nav-button active'
            }

            let sectionLabel = section.label
            let accessibleSectionLabel = section.label
            if (section.id === 'cart' && cartItemCount > 0) {
              sectionLabel = `${section.label} (${cartItemCount})`
              accessibleSectionLabel = `Cart, ${cartItemCount} items`
            }
            if (section.id === 'notifications' && unreadNotificationCount > 0) {
              sectionLabel = `${section.label} (${unreadNotificationCount} unread)`
              accessibleSectionLabel = `Notifications, ${unreadNotificationCount} unread`
            }

            return (
              <button
                className={buttonClass}
                type="button"
                key={section.id}
                aria-pressed={activeSection === section.id}
                aria-label={accessibleSectionLabel}
                onClick={() => showSection(section.id)}
              >
                <CustomerSectionIcon name={section.icon} />
                <span className="customer-nav-desktop-label">{sectionLabel}</span>
                <span className="customer-nav-mobile-label">{section.mobileLabel}</span>
                {section.id === 'cart' && cartItemCount > 0 && (
                  <span className="customer-nav-count" aria-hidden="true">{cartItemCount}</span>
                )}
                {section.id === 'notifications' && unreadNotificationCount > 0 && (
                  <span className="customer-nav-count" aria-hidden="true">{unreadNotificationCount}</span>
                )}
                {activeSection === section.id && <span className="customer-nav-current-mark" aria-hidden="true" />}
              </button>
            )
          })}
        </nav>

        <div className="customer-sidebar-footer">
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
          <button className="customer-signout-button" type="button" onClick={signOut} disabled={isSigningOut}>
            {signOutButtonLabel}
          </button>
        </div>
      </aside>

      <main className="customer-main">
        <header className={customerTopbarClassName}>
          <p>{activeSectionLabel}</p>
          <a className="customer-brand customer-topbar-brand" href="/" aria-label="MediFind home">
            <img src="/medifind-mark.svg" alt="" width="32" height="32" />
            <span>MediFind</span>
          </a>
          <div className="customer-account-chip">
            <span className="customer-account-avatar" aria-hidden="true">{firstName.charAt(0).toUpperCase()}</span>
            <span>{accountDisplayName}</span>
          </div>
          <div className="customer-mobile-actions">
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
            <button className="customer-signout-button" type="button" onClick={signOut} disabled={isSigningOut}>{signOutButtonLabel}</button>
          </div>
          {cartMessage && activeSection !== 'cart' && (
            <div className="customer-cart-feedback" data-tone={cartMessageTone} role="status">
              <span>{cartMessage}</span>
              <button
                className="customer-cart-feedback-dismiss"
                type="button"
                onClick={() => setCartMessage('')}
              >
                Dismiss
              </button>
            </div>
          )}
        </header>

        <div className="customer-workspace">
          {accountMessage && <p className="customer-page-message" role="status">{accountMessage}</p>}
          {pageMessage && <p className="customer-page-message" role="alert">{pageMessage}</p>}

          {!accountMessage && account && (
            <>
              {activeSection === 'overview' && (
                <section className="customer-overview" aria-labelledby="customer-welcome-title">
                  <div className="customer-overview-hero">
                    <div className="customer-overview-hero-copy">
                      <p className="customer-overview-kicker">MediFind care dashboard</p>
                      <h1 id="customer-welcome-title">Good to see you, {firstName}.</h1>
                      <p>Search trusted medicines and pharmacies around you.</p>
                    </div>

                    <DashboardSearchForm
                      inputId="dashboard-search"
                      searchType={searchType}
                      searchText={searchText}
                      isSearching={isSearching}
                      onSearchTypeChange={changeSearchType}
                      onSearchTextChange={setSearchText}
                      onSubmit={handleSearch}
                    />
                  </div>

                  {searchMessage && <p className="customer-inline-message" role="status">{searchMessage}</p>}
                  {(searchResults.length > 0 || isSearching || (searchMessage && searchText.trim())) && <DashboardSearchResults
                    searchType={searchType}
                    results={searchResults}
                    quantities={selectedQuantities}
                    onQuantityChange={updateSelectedQuantity}
                    onAddToCart={addMedicineToCart}
                    onSearchTypeChange={searchWithCategory}
                    isSearching={isSearching}
                  />}

                  <div className="customer-overview-shortcuts" aria-label="Care shortcuts">
                    <button className="customer-overview-shortcut" type="button" onClick={() => showSection('discover')}>
                      <span className="customer-overview-shortcut-icon"><CustomerSectionIcon name="search" /></span>
                      <span><strong>Find medicine</strong><small>Search by name or ingredient</small></span>
                      <span className="customer-overview-shortcut-arrow" aria-hidden="true" />
                    </button>
                    <button className="customer-overview-shortcut" type="button" onClick={() => showSection('prescriptions')}>
                      <span className="customer-overview-shortcut-icon"><CustomerSectionIcon name="prescription" /></span>
                      <span><strong>Prescriptions</strong><small>Review your prescription details</small></span>
                      <span className="customer-overview-shortcut-arrow" aria-hidden="true" />
                    </button>
                    <button className="customer-overview-shortcut" type="button" onClick={() => showSection('reminders')}>
                      <span className="customer-overview-shortcut-icon"><CustomerSectionIcon name="reminders" /></span>
                      <span><strong>Reminders</strong><small>Manage your medicine schedule</small></span>
                      <span className="customer-overview-shortcut-arrow" aria-hidden="true" />
                    </button>
                  </div>

                  <section className="customer-nearby-section" aria-labelledby="nearby-section-title">
                    <header className="customer-nearby-heading">
                      <div>
                        <p className="customer-nearby-kicker">Around your saved location</p>
                        <h2 id="nearby-section-title">Nearby pharmacies and stock</h2>
                        <p>Check verified pharmacies and available medicines close to home.</p>
                      </div>
                      <button className="customer-primary-button" type="button" onClick={loadNearbyMedicines} disabled={isLoadingNearby}>
                        {nearbyButtonLabel}
                      </button>
                    </header>
                    {nearbyMessage && <p className="customer-inline-message" role="status">{nearbyMessage}</p>}
                    <div className="customer-nearby-results">
                      <SearchCategoryTabs
                        selectedType={nearbyCategory}
                        onSelect={setNearbyCategory}
                        medicineCount={nearbyMedicines.length}
                        pharmacyCount={nearbyPharmacies.length}
                        isBusy={isLoadingNearby}
                      />
                      <div className="customer-nearby-results-grid">
                        {nearbyCategory === 'pharmacies' && (
                          <section className="customer-nearby-column" aria-label="Nearby pharmacies">
                            {nearbyPharmacies.length > 0 && <PharmacyResults pharmacies={nearbyPharmacies} />}
                            {nearbyPharmacies.length === 0 && isLoadingNearby && <p className="customer-nearby-empty">Looking for nearby pharmacies...</p>}
                            {nearbyPharmacies.length === 0 && !isLoadingNearby && nearbySearchComplete && <p className="customer-nearby-empty">No pharmacy results are available for this search.</p>}
                            {nearbyPharmacies.length === 0 && !isLoadingNearby && !nearbySearchComplete && <p className="customer-nearby-empty">Choose Find nearby to see verified pharmacy locations.</p>}
                          </section>
                        )}
                        {nearbyCategory === 'medicines' && (
                          <section className="customer-nearby-column" aria-label="Nearby medicines">
                            {nearbyMedicines.length > 0 && (
                              <MedicineResults
                                items={nearbyMedicines}
                                quantities={selectedQuantities}
                                onQuantityChange={updateSelectedQuantity}
                                onAddToCart={addMedicineToCart}
                              />
                            )}
                            {nearbyMedicines.length === 0 && isLoadingNearby && <p className="customer-nearby-empty">Checking nearby medicine stock...</p>}
                            {nearbyMedicines.length === 0 && !isLoadingNearby && nearbySearchComplete && <p className="customer-nearby-empty">No medicine results are available for this search.</p>}
                            {nearbyMedicines.length === 0 && !isLoadingNearby && !nearbySearchComplete && <p className="customer-nearby-empty">Available stock will appear here after you search nearby.</p>}
                          </section>
                        )}
                      </div>
                    </div>
                  </section>
                </section>
              )}

              {activeSection === 'discover' && (
                <section aria-labelledby="discover-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Medicine and pharmacy search</p>
                    <h1 id="discover-title">Find what you need.</h1>
                    <p>Search by medicine name or active ingredient, or find a verified pharmacy.</p>
                  </div>
                  <DashboardSearchForm
                    inputId="discover-search"
                    searchType={searchType}
                    searchText={searchText}
                    isSearching={isSearching}
                    onSearchTypeChange={changeSearchType}
                    onSearchTextChange={setSearchText}
                    onSubmit={handleSearch}
                  />
                  {searchMessage && <p className="customer-inline-message" role="status">{searchMessage}</p>}
                  {(searchResults.length > 0 || isSearching || (searchMessage && searchText.trim())) && <DashboardSearchResults
                    searchType={searchType}
                    results={searchResults}
                    quantities={selectedQuantities}
                    onQuantityChange={updateSelectedQuantity}
                    onAddToCart={addMedicineToCart}
                    onSearchTypeChange={searchWithCategory}
                    isSearching={isSearching}
                  />}
                </section>
              )}

              {activeSection === 'cart' && (
                <section aria-labelledby="cart-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Your selections</p>
                    <h1 id="cart-title">Cart</h1>
                  <p>Your saved cart stays with your account. Prices remain hidden until the payment step.</p>
                  </div>
                  {cartMessage && <p className="customer-inline-message" role="status">{cartMessage}</p>}
                  {cartItems.length === 0 && (
                    <div className="customer-dashboard-panel customer-empty-panel">
                      <h2>Your cart is empty.</h2>
                      <p>Search medicines and add the items you need.</p>
                      <button className="customer-primary-button" type="button" onClick={() => showSection('discover')}>
                        Find medicines
                      </button>
                    </div>
                  )}
                  {cartItems.length > 0 && (
                    <div className="customer-dashboard-panel">
                      <div className="customer-panel-heading">
                        <div><h2>Items from pharmacies</h2><p>Each pharmacy fulfils its own items.</p></div>
                        <span>{cartItemCount} items</span>
                      </div>
                      <div className="customer-pharmacy-list">
                        {cartItems.map((item) => (
                          <article className="customer-cart-row" key={item.key}>
                            <div>
                              <h3>{item.brandName}{item.strength && ` · ${item.strength}`}</h3>
                              <p>{item.pharmacyName}</p>
                              <p className="customer-price-note">Price will appear when you proceed to payment.</p>
                            </div>
                            <label className="customer-quantity-control">
                              <span>Quantity</span>
                              <input
                                type="number"
                                min="1"
                                max={item.availableQuantity}
                                value={item.quantity}
                                onChange={(event) => updateCartQuantity(item.key, event.target.value)}
                                onBlur={() => saveCartQuantity(item)}
                              />
                            </label>
                            <button className="customer-remove-button" type="button" onClick={() => removeCartItem(item)}>
                              Remove
                            </button>
                          </article>
                        ))}
                      </div>
                      <div className="customer-checkout-note">
                        <div>
                          <strong>Payment is not connected yet.</strong>
                          <p>Your cart is saved. Paystack, delivery fees, and payment options are not connected yet.</p>
                        </div>
                        <button className="customer-primary-button" type="button" disabled>Continue to payment</button>
                      </div>
                    </div>
                  )}
                </section>
              )}

              {activeSection === 'prescriptions' && (
                <section aria-labelledby="prescription-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Prescription care</p>
                    <h1 id="prescription-title">Your prescriptions</h1>
                    <p>Prescriptions are reviewed by a pharmacist before prescription medicines can be fulfilled.</p>
                  </div>
                  <section className="customer-dashboard-panel customer-upload-panel">
                    <h2>Upload a prescription</h2>
                    <p>Choose a clear photo or PDF. This preview only selects the file in your browser; it does not upload or validate it.</p>
                    <label className="customer-file-picker" htmlFor="prescription-file">Choose prescription file</label>
                    <input className="customer-file-input" id="prescription-file" type="file" accept="image/*,.pdf,application/pdf" onChange={handlePrescriptionFile} />
                    {prescriptionFileName && <p className="customer-inline-message" role="status">Selected: {prescriptionFileName}. It has not been sent to MediFind.</p>}
                    <div className="customer-feature-status">
                      <span>File upload not connected</span>
                      <p>Prescription status is loaded from your account. Secure file storage and pharmacist review are not connected yet.</p>
                    </div>
                    {prescriptions.length > 0 && (
                      <div className="customer-pharmacy-list">
                        {prescriptions.map((prescription) => (
                          <article className="customer-reminder-row" key={prescription.prescriptionId}>
                            <div>
                              <h3>Prescription {prescription.prescriptionId}</h3>
                              <p>Review status: {prescription.status}</p>
                              {prescription.doctorName && <p>Doctor: {prescription.doctorName}</p>}
                            </div>
                            <time>{new Date(prescription.uploadedAt).toLocaleDateString()}</time>
                          </article>
                        ))}
                      </div>
                    )}
                  </section>
                </section>
              )}

              {activeSection === 'orders' && (
                <section aria-labelledby="orders-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Order history</p>
                    <h1 id="orders-title">Your orders</h1>
                    <p>Check status for orders placed with MediFind.</p>
                  </div>
                  {orders.length === 0 && (
                    <div className="customer-dashboard-panel customer-empty-panel">
                      <h2>No orders to show.</h2>
                      <p>Order placement and payment are not connected yet. Orders will appear here after checkout becomes available.</p>
                      <button className="customer-outline-button" type="button" onClick={() => showSection('discover')}>
                        Search medicines
                      </button>
                    </div>
                  )}
                  {orders.length > 0 && (
                    <div className="customer-dashboard-panel customer-pharmacy-list">
                      {orders.map((order) => {
                        let deliveryStatus = 'Delivery not assigned yet'
                        if (order.deliveryStatus) {
                          deliveryStatus = `Delivery: ${order.deliveryStatus}`
                        }
                        return (
                          <article className="customer-reminder-row" key={order.orderId}>
                            <div>
                              <h3>Order {order.orderId} · {order.pharmacyName}</h3>
                              <p>Order status: {order.orderStatus}</p>
                              <p>{deliveryStatus}</p>
                            </div>
                            <time>{new Date(order.createdAt).toLocaleDateString()}</time>
                          </article>
                        )
                      })}
                    </div>
                  )}
                </section>
              )}

              {activeSection === 'reminders' && (
                <section aria-labelledby="reminders-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Medication schedule</p>
                    <h1 id="reminders-title">Reminders</h1>
                    <p>Set one or more times for each day. In-app alerts appear in Notifications when they are due.</p>
                  </div>
                  <section className="customer-dashboard-panel customer-reminder-panel">
                    <form className="customer-reminder-form" onSubmit={addReminder}>
                      <div className="customer-reminder-field">
                        <label htmlFor="reminder-type">Reminder</label>
                        <select id="reminder-type" value={reminderType} onChange={(event) => setReminderType(event.target.value)}>
                          <option value="Dose">Dose</option>
                          <option value="Refill">Refill</option>
                        </select>
                      </div>
                      <div className="customer-reminder-field">
                        <label htmlFor="reminder-medicine">Medicine name</label>
                        <input id="reminder-medicine" value={reminderName} onChange={(event) => setReminderName(event.target.value)} placeholder="For example, your medicine name" required />
                      </div>
                      <fieldset className="customer-reminder-times">
                        <legend>Times each day</legend>
                        {reminderTimes.map((reminderTime, index) => (
                          <div className="customer-reminder-time-input" key={index}>
                            <label htmlFor={`reminder-time-${index}`}>Time {index + 1}</label>
                            <input
                              id={`reminder-time-${index}`}
                              type="time"
                              value={reminderTime}
                              onChange={(event) => changeReminderTime(index, event.target.value)}
                              required
                            />
                            {reminderTimes.length > 1 && (
                              <button
                                className="customer-outline-button"
                                type="button"
                                onClick={() => removeReminderTime(index)}
                                aria-label={`Remove time ${index + 1}`}
                              >
                                Remove time
                              </button>
                            )}
                          </div>
                        ))}
                        <button className="customer-outline-button customer-add-reminder-time" type="button" onClick={addReminderTimeField}>
                          Add another time
                        </button>
                      </fieldset>
                      <div className="customer-reminder-field">
                        <label htmlFor="reminder-start-date">Start date</label>
                        <input id="reminder-start-date" type="date" value={reminderStartDate} onChange={(event) => setReminderStartDate(event.target.value)} required />
                      </div>
                      <div className="customer-reminder-field">
                        <label htmlFor="reminder-end-date">End date (optional)</label>
                        <input id="reminder-end-date" type="date" min={reminderStartDate} value={reminderEndDate} onChange={(event) => setReminderEndDate(event.target.value)} />
                      </div>
                      <button className="customer-primary-button" type="submit">Add reminder</button>
                    </form>
                    <div className="customer-feature-status">
                      <span>Saved to your account</span>
                      <p>Your reminder details are stored in the database. Email, browser push, and SMS alerts are not connected.</p>
                    </div>
                    {reminders.length === 0 && <p className="customer-empty-state">No saved reminders yet.</p>}
                    {reminders.map((reminder) => (
                      <article className="customer-reminder-row" key={reminder.id}>
                        <div>
                          <h3>{reminder.medicineName}</h3>
                          <p>{describeReminderTimes(reminder)}</p>
                          <p>Starts: {formatCustomerDate(reminder.reminderStartDate)}</p>
                          {reminder.reminderEndDate && <p>Ends: {formatCustomerDate(reminder.reminderEndDate)}</p>}
                        </div>
                        <button className="customer-remove-button" type="button" onClick={() => deleteReminder(reminder.id)}>
                          Remove
                        </button>
                      </article>
                    ))}
                  </section>
                </section>
              )}

              {activeSection === 'notifications' && (
                <section aria-labelledby="notifications-title">
                  <div className="customer-section-heading">
                    <p className="customer-greeting">Your reminder alerts</p>
                    <h1 id="notifications-title">Notifications</h1>
                    <p>In-app reminders appear here when their scheduled times are due.</p>
                  </div>
                  <section className="customer-dashboard-panel customer-notifications-panel">
                    <div className="customer-panel-heading">
                      <div>
                        <h2>Recent notifications</h2>
                        <p>{unreadNotificationCount} unread</p>
                      </div>
                      {unreadNotificationCount > 0 && (
                        <button className="customer-outline-button" type="button" onClick={markAllNotificationsRead}>
                          Mark all as read
                        </button>
                      )}
                    </div>
                    {notifications.length === 0 && (
                      <p className="customer-empty-state">No notifications yet. A reminder will appear here when its scheduled time is due.</p>
                    )}
                    {notifications.map((notification) => (
                      <article
                        className="customer-notification-row"
                        key={notification.id}
                        aria-label={notification.readAt ? 'Read notification' : 'Unread notification'}
                      >
                        <div>
                          <h3>{notification.title}</h3>
                          <p>{notification.message}</p>
                          <time dateTime={notification.scheduledFor}>
                            {formatNotificationDateTime(notification.scheduledFor)}
                          </time>
                        </div>
                        {!notification.readAt && (
                          <button
                            className="customer-outline-button"
                            type="button"
                            onClick={() => markNotificationRead(notification)}
                          >
                            Mark as read
                          </button>
                        )}
                      </article>
                    ))}
                    <div className="customer-feature-status">
                      <span>Delivery status</span>
                      <p>Notifications are saved in MediFind and refresh while this dashboard is open. Email, SMS, and browser push are not connected.</p>
                    </div>
                  </section>
                </section>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  )
}
