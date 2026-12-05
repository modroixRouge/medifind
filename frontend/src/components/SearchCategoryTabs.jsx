// Lets customers switch between medicine and pharmacy results without scrolling to the search form.
export default function SearchCategoryTabs({
  selectedType,
  onSelect,
  medicineCount,
  pharmacyCount,
  isBusy = false,
}) {
  return (
    <nav className="search-category-tabs" aria-label="Choose search results">
      <button
        className="search-category-tab"
        type="button"
        aria-pressed={selectedType === 'medicines'}
        disabled={isBusy}
        onClick={() => onSelect('medicines')}
      >
        <span>Medicines</span>
        {typeof medicineCount === 'number' && <span className="search-category-count">{medicineCount}</span>}
      </button>
      <button
        className="search-category-tab"
        type="button"
        aria-pressed={selectedType === 'pharmacies'}
        disabled={isBusy}
        onClick={() => onSelect('pharmacies')}
      >
        <span>Pharmacies</span>
        {typeof pharmacyCount === 'number' && <span className="search-category-count">{pharmacyCount}</span>}
      </button>
    </nav>
  )
}
