// Home: restaurants near the chosen location, with filters and sorting.
// Phones: one column, chip row + "Sort & filter" sheet. md (768px+): filters on the left.
// lg (1024px+): squad/cart panel on the right (Phase 4).
import { useEffect, useMemo, useState } from "react";
import { apiGet } from "../api/client.js";
import FilterPanel from "../components/discovery/FilterPanel.jsx";
import RestaurantCard from "../components/discovery/RestaurantCard.jsx";
import BottomSheet from "../components/ui/BottomSheet.jsx";
import Chip from "../components/ui/Chip.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import PhasePlaceholder from "../components/ui/PhasePlaceholder.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { QUICK_FILTERS, SORT_OPTIONS, allCuisines, applyFilters, toggleQuickFilter } from "../lib/filters.js";

const FILTERS_KEY = "squadsync_filters";
const NO_FILTERS = { quick: [], cuisines: [], sort: "relevance" };

// Filters survive opening a menu and coming back (sessionStorage lasts until the tab closes).
function readSavedFilters() {
  try {
    return { ...NO_FILTERS, ...JSON.parse(sessionStorage.getItem(FILTERS_KEY)) };
  } catch {
    return NO_FILTERS;
  }
}

export default function HomePage() {
  const { location, setLocation, campusError, reloadCampus, openPicker } = useDeliveryLocation();
  const [restaurants, setRestaurants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0); // bump to fetch again ("Try again")
  const [filters, setFilters] = useState(readSavedFilters);
  const [sheetOpen, setSheetOpen] = useState(false);

  useEffect(() => {
    sessionStorage.setItem(FILTERS_KEY, JSON.stringify(filters));
  }, [filters]);

  // Fetch restaurants whenever the delivery location changes.
  const lat = location?.lat;
  const lng = location?.lng;
  useEffect(() => {
    if (lat === undefined) return;
    let ignore = false; // if the location changes mid-request, drop the old answer
    setLoading(true);
    setError("");
    apiGet(`/api/restaurants?lat=${lat}&lng=${lng}`)
      .then((data) => !ignore && setRestaurants(data))
      .catch((err) => !ignore && setError(err.message))
      .finally(() => !ignore && setLoading(false));
    return () => {
      ignore = true;
    };
  }, [lat, lng, reloadKey]);

  const cuisines = useMemo(() => allCuisines(restaurants), [restaurants]);
  const shown = useMemo(() => applyFilters(restaurants, filters), [restaurants, filters]);
  const openCount = shown.filter((r) => r.is_open).length;
  const activeCount = filters.quick.length + filters.cuisines.length;
  const sortLabel = SORT_OPTIONS.find((option) => option.id === filters.sort)?.label;
  const clearFilters = () => setFilters({ ...filters, quick: [], cuisines: [] });

  if (campusError) return <ErrorBox message={campusError} onRetry={reloadCampus} />;
  if (!location) return <SkeletonCards />;

  let listContent;
  if (loading) {
    listContent = <SkeletonCards />;
  } else if (error) {
    listContent = <ErrorBox message={error} onRetry={() => setReloadKey((k) => k + 1)} />;
  } else if (restaurants.length === 0) {
    listContent = (
      <EmptyState emoji="🗺️" title={`No restaurants deliver to ${location.label} yet`}>
        <button onClick={openPicker} className="font-semibold text-brand-600 hover:underline">
          Try another spot
        </button>
      </EmptyState>
    );
  } else if (shown.length === 0) {
    listContent = (
      <EmptyState emoji="🔍" title="No restaurants match these filters">
        <button onClick={clearFilters} className="font-semibold text-brand-600 hover:underline">
          Clear filters
        </button>
      </EmptyState>
    );
  } else {
    listContent = (
      // grid-cols-1 lets the column shrink to the screen; without it, long one-line text widens the page.
      <div className="grid grid-cols-1 gap-3">
        {shown.map((r) => (
          <RestaurantCard key={r.id} restaurant={r} />
        ))}
      </div>
    );
  }

  return (
    <>
      <div className="grid grid-cols-1 gap-6 md:grid-cols-[210px_minmax(0,1fr)] lg:grid-cols-[220px_minmax(0,1fr)_260px]">
        <aside className="hidden md:block">
          <div className="sticky top-20 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
            <FilterPanel filters={filters} onChange={setFilters} cuisines={cuisines} />
          </div>
        </aside>

        <section className="min-w-0">
          {location.note && (
            <div className="mb-3 flex items-start gap-2 rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-800">
              <span aria-hidden="true">ℹ️</span>
              <p className="flex-1">{location.note}</p>
              <button
                onClick={() => setLocation({ ...location, note: "" })}
                className="font-semibold"
                aria-label="Dismiss"
              >
                ✕
              </button>
            </div>
          )}

          <h1 className="text-xl font-extrabold md:text-2xl">What's the squad craving? 😋</h1>
          <p className="mt-0.5 text-sm text-stone-500">
            Delivering to{" "}
            <button onClick={openPicker} className="font-semibold text-stone-700 underline decoration-dotted">
              {location.label}
            </button>
            {!loading && !error && restaurants.length > 0 && (
              <>
                {" "}
                · {openCount} open now · {sortLabel}
              </>
            )}
          </p>

          {/* Phones: quick filters in a sideways-scrolling row; everything else in a bottom sheet */}
          <div className="-mx-4 mt-3 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] md:hidden">
            <Chip active={activeCount > 0 || filters.sort !== "relevance"} onClick={() => setSheetOpen(true)}>
              ⚙️ Sort & filter{activeCount > 0 ? ` (${activeCount})` : ""}
            </Chip>
            {QUICK_FILTERS.map((f) => (
              <Chip
                key={f.id}
                active={filters.quick.includes(f.id)}
                onClick={() => setFilters({ ...filters, quick: toggleQuickFilter(filters.quick, f.id) })}
              >
                {f.emoji} {f.label}
              </Chip>
            ))}
          </div>

          <div className="mt-4">{listContent}</div>
        </section>

        <aside className="hidden lg:block">
          <div className="sticky top-20">
            <PhasePlaceholder title="👥 Your squad & cart" phase={4}>
              Start a group order from any menu. Members, their items and per-person totals will show here, live.
            </PhasePlaceholder>
          </div>
        </aside>
      </div>

      <BottomSheet open={sheetOpen} onClose={() => setSheetOpen(false)} title="Sort & filter">
        <FilterPanel filters={filters} onChange={setFilters} cuisines={cuisines} />
        <button
          onClick={() => setSheetOpen(false)}
          className="mt-5 w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600"
        >
          Show {shown.length} restaurants
        </button>
      </BottomSheet>
    </>
  );
}

function EmptyState({ emoji, title, children }) {
  return (
    <div className="rounded-2xl bg-white px-4 py-10 text-center shadow-sm ring-1 ring-stone-200">
      <div className="text-4xl" aria-hidden="true">
        {emoji}
      </div>
      <p className="mt-2 font-semibold">{title}</p>
      <div className="mt-2 text-sm">{children}</div>
    </div>
  );
}
