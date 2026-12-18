// Home: restaurants near the chosen location, with filters, sorting and deadline badges.
// Phones: one column, chip row + "Sort & filter" sheet. md (768px+): filters on the left.
// lg (1024px+): squad/cart panel on the right (components/cart/CartSidebar.jsx).
// The list is refetched every minute so badges and open/closed follow the server clock.
import { useEffect, useMemo, useState } from "react";
import { apiGet } from "../api/client.js";
import CartSidebar from "../components/cart/CartSidebar.jsx";
import DeadlineBar from "../components/discovery/DeadlineBar.jsx";
import FilterPanel from "../components/discovery/FilterPanel.jsx";
import RestaurantCard from "../components/discovery/RestaurantCard.jsx";
import BottomSheet from "../components/ui/BottomSheet.jsx";
import Chip from "../components/ui/Chip.jsx";
import DataSourceBadge from "../components/ui/DataSourceBadge.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import { useSquadQuery } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { needByQuery, useNeedBy } from "../context/NeedByContext.jsx";
import { QUICK_FILTERS, SORT_OPTIONS, allCuisines, applyFilters, toggleQuickFilter } from "../lib/filters.js";
import { useTick } from "../lib/useTick.js";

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
  const { needBy, openNeedByPicker } = useNeedBy();
  const [result, setResult] = useState(null); // { query, data }: the last answer and what we asked
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0); // bump to fetch again ("Try again")
  const [filters, setFilters] = useState(readSavedFilters);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [showLate, setShowLate] = useState(false); // 🔴 restaurants are hidden until asked for
  const tick = useTick(); // +1 every minute -> refetch

  useEffect(() => {
    sessionStorage.setItem(FILTERS_KEY, JSON.stringify(filters));
  }, [filters]);

  // Fetch when the location or deadline (mine or my squad's) changes, and again every minute.
  const { squadQuery, squadKey } = useSquadQuery();
  const query = location ? `lat=${location.lat}&lng=${location.lng}${needByQuery(needBy)}${squadQuery}` : null;
  useEffect(() => {
    if (!query) return;
    let ignore = false; // if the question changes mid-request, drop the old answer
    setError("");
    apiGet(`/api/restaurants?${query}`)
      .then((data) => !ignore && setResult({ query, data }))
      .catch((err) => !ignore && setError(err.message));
    return () => {
      ignore = true;
    };
  }, [query, reloadKey, tick, squadKey]);

  // Only use an answer to the CURRENT question. A minute-refresh keeps the old list on screen
  // (no skeleton flash); a new location or deadline shows the skeleton until its answer arrives.
  const current = result?.query === query ? result.data : null;
  const loading = !current && !error;
  const restaurants = current?.restaurants ?? [];

  const cuisines = useMemo(() => allCuisines(restaurants), [restaurants]);
  const shown = useMemo(() => applyFilters(restaurants, filters), [restaurants, filters]);
  const onTime = shown.filter((r) => r.badge !== "late");
  const late = shown.filter((r) => r.badge === "late");
  const openCount = shown.filter((r) => r.is_open).length;
  const activeCount = filters.quick.length + filters.cuisines.length;
  const sortLabel = SORT_OPTIONS.find((option) => option.id === filters.sort)?.label;
  const clearFilters = () => setFilters({ ...filters, quick: [], cuisines: [] });

  if (campusError) return <ErrorBox message={campusError} onRetry={reloadCampus} />;
  if (!location) return <SkeletonCards />;

  let listContent;
  if (loading) {
    listContent = <SkeletonCards />;
  } else if (!current) {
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
  } else if (onTime.length === 0 && !showLate) {
    const { deadline } = current;
    listContent = (
      <EmptyState
        emoji="⏰"
        title={
          deadline.status === "passed"
            ? `${deadline.message}, so no restaurant can make it`
            : `No restaurant can deliver before ${deadline.due_label} (${deadline.label})`
        }
      >
        <button onClick={openNeedByPicker} className="font-semibold text-brand-600 hover:underline">
          Change deadline
        </button>
        {" · "}
        <button onClick={() => setShowLate(true)} className="font-semibold text-brand-600 hover:underline">
          Show all {late.length} anyway
        </button>
      </EmptyState>
    );
  } else {
    // On-time restaurants first; the 🔴 ones only when asked for, at the end.
    const visible = showLate ? [...onTime, ...late] : onTime;
    listContent = (
      // grid-cols-1 lets the column shrink to the screen; without it, long one-line text widens the page.
      <div className="grid grid-cols-1 gap-3">
        {visible.map((r) => (
          <RestaurantCard key={r.id} restaurant={r} />
        ))}
        {late.length > 0 && (
          <button
            onClick={() => setShowLate(!showLate)}
            className="rounded-2xl border border-dashed border-stone-300 px-4 py-3 text-sm font-semibold text-stone-600 hover:bg-white"
          >
            {showLate
              ? "Hide the ones that won't make it"
              : `🔴 ${late.length} ${late.length === 1 ? "restaurant" : "restaurants"} won't make it in time · Show`}
          </button>
        )}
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

          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 className="text-xl font-extrabold md:text-2xl">What's the squad craving? 😋</h1>
            {current && <DataSourceBadge source={current.data_source} />}
          </div>
          <p className="mt-0.5 text-sm text-stone-500">
            Delivering to{" "}
            <button onClick={openPicker} className="font-semibold text-stone-700 underline decoration-dotted">
              {location.label}
            </button>
            {restaurants.length > 0 && (
              <>
                {" "}
                · {openCount} open now · {sortLabel}
              </>
            )}
          </p>

          <div className="mt-3">
            <DeadlineBar deadline={current?.deadline} squad={current?.squad_deadline} nowLabel={current?.now_label} />
          </div>
          {/* A minute-refresh failed: keep showing the last list, but say it may be out of date. */}
          {current && error && (
            <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
              Couldn't refresh ({error}). Showing the list from {current.now_label}.
            </p>
          )}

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
            <CartSidebar />
          </div>
        </aside>
      </div>

      <BottomSheet open={sheetOpen} onClose={() => setSheetOpen(false)} title="Sort & filter">
        <FilterPanel filters={filters} onChange={setFilters} cuisines={cuisines} />
        <button
          onClick={() => setSheetOpen(false)}
          className="mt-5 w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600"
        >
          Show {showLate ? shown.length : onTime.length} restaurants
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
