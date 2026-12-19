// Shared by the home page and the category pages:
//   <RestaurantExplorer>  filter pills + sort + "Restaurants to explore" photo-card grid
//   <Carousel>            a sideways row with ← → buttons on wider screens
//   <LoadingGrid>         grey placeholder cards while the list loads
// Filtering and sorting run in the browser (lib/filters.js); the backend already worked out
// distance, ETA, open/closed and the 🟢/🟠/🔴 badges.
import { FilterIcon } from "../ui/Icons.jsx";
import { useEffect, useMemo, useRef, useState } from "react";
import { useVegOnly } from "../../lib/useVegOnly.js";
import { QUICK_FILTERS, SORT_OPTIONS, allCuisines, applyFilters, toggleQuickFilter } from "../../lib/filters.js";
import { restaurantPhotosInOrder } from "../../lib/photos.js";
import { useCategories } from "../../lib/useCategories.js";
import BottomSheet from "../ui/BottomSheet.jsx";
import { Chevron } from "../ui/Icons.jsx";
import { ErrorBox } from "../ui/LoadState.jsx";
import FilterPanel from "./FilterPanel.jsx";
import RestaurantCard from "./RestaurantCard.jsx";

const NO_FILTERS = { quick: [], cuisines: [], sort: "relevance" };

// Filters survive opening a menu and coming back (sessionStorage lasts until the tab closes).
function readSavedFilters(key) {
  try {
    return { ...NO_FILTERS, ...JSON.parse(sessionStorage.getItem(key)) };
  } catch {
    return NO_FILTERS;
  }
}

// Cards grid: the number of columns follows the space this grid actually has (a container query),
// not the window, because the nav sidebar and the cart sidebar take some of the width.
const GRID = "grid grid-cols-1 gap-6 @lg:grid-cols-2 @3xl:grid-cols-3 @6xl:grid-cols-4";

/**
 * restaurants: the list from the backend (null while loading); error/onRetry: a failed first load.
 * deadline: the answer's deadline (for the "nothing makes it" message); showLate/setShowLate: 🔴 hidden
 * until asked for. emptyState: what to show when the backend found no restaurants at all.
 */
export function RestaurantExplorer({
  restaurants,
  error,
  onRetry,
  deadline,
  showLate,
  setShowLate,
  onChangeDeadline,
  title = "Restaurants to explore",
  filtersKey = "squadsync_filters",
  emptyState,
}) {
  const [vegOnly, setVegOnly] = useVegOnly();
  const [savedFilters, setFilters] = useState(() => readSavedFilters(filtersKey));
  const [sheetOpen, setSheetOpen] = useState(false);
  // The "Pure Veg" chip IS the shared veg choice (lib/useVegOnly.js): on here = veg-only menus too.
  const filters = useMemo(() => {
    const others = savedFilters.quick.filter((id) => id !== "pure_veg" && !(vegOnly && id === "non_veg"));
    return { ...savedFilters, quick: vegOnly ? [...others, "pure_veg"] : others };
  }, [savedFilters, vegOnly]);
  function changeFilters(next) {
    setVegOnly(next.quick.includes("pure_veg"));
    setFilters(next);
  }

  useEffect(() => {
    sessionStorage.setItem(filtersKey, JSON.stringify(savedFilters));
  }, [savedFilters, filtersKey]);

  const list = useMemo(() => restaurants ?? [], [restaurants]);
  const cuisines = useMemo(() => allCuisines(list), [list]);
  const shown = useMemo(() => applyFilters(list, filters), [list, filters]);
  const onTime = shown.filter((r) => r.badge !== "late");
  const late = shown.filter((r) => r.badge === "late");
  const visible = showLate ? [...onTime, ...late] : onTime; // on-time first, 🔴 at the end
  const categories = useCategories();
  const photos = restaurantPhotosInOrder(visible, categories); // neighbouring cards get different photos where we can
  const clearFilters = () => changeFilters({ ...filters, quick: [], cuisines: [] });

  let content;
  if (restaurants == null) {
    content = error ? <ErrorBox message={error} onRetry={onRetry} /> : <LoadingGrid />;
  } else if (list.length === 0) {
    content = emptyState;
  } else if (shown.length === 0) {
    content = (
      <EmptyState emoji="🔍" title="No restaurants match these filters">
        <button onClick={clearFilters} className="font-semibold text-brand-600 hover:underline">
          Clear filters
        </button>
      </EmptyState>
    );
  } else if (onTime.length === 0 && !showLate) {
    content = (
      <EmptyState
        emoji="⏰"
        title={
          deadline?.status === "passed"
            ? `${deadline.message}, so no restaurant can make it`
            : `No restaurant can deliver before ${deadline?.due_label} (${deadline?.label})`
        }
      >
        <button onClick={onChangeDeadline} className="font-semibold text-brand-600 hover:underline">
          Change deadline
        </button>
        {" · "}
        <button onClick={() => setShowLate(true)} className="font-semibold text-brand-600 hover:underline">
          Show all {late.length} anyway
        </button>
      </EmptyState>
    );
  } else {
    content = (
      <div className="@container">
        <div className={GRID}>
          {visible.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} photo={photos.get(r.id)} />
          ))}
        </div>
        {late.length > 0 && (
          <button
            onClick={() => setShowLate(!showLate)}
            className="mt-6 w-full rounded-2xl border border-dashed border-stone-300 px-4 py-3 text-sm font-semibold text-stone-600 hover:bg-white"
          >
            {showLate
              ? "Hide the ones that won't make it"
              : `Show ${late.length} more ${late.length === 1 ? "restaurant" : "restaurants"} that won't make it in time`}
          </button>
        )}
      </div>
    );
  }

  return (
    <section>
      <FilterBar filters={filters} setFilters={changeFilters} openSheet={() => setSheetOpen(true)} />

      <h2 className="mt-6 mb-4 text-2xl font-extrabold tracking-tight">
        {title}
        {restaurants && (
          <span className="ml-2 text-base font-medium text-stone-400">
            {visible.length} {visible.length === 1 ? "place" : "places"}
          </span>
        )}
      </h2>
      {content}

      <BottomSheet
        open={sheetOpen}
        onClose={() => setSheetOpen(false)}
        title="Sort & filter"
        footer={
          <button
            onClick={() => setSheetOpen(false)}
            className="w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600"
          >
            Show {visible.length} restaurants
          </button>
        }
      >
        <FilterPanel filters={filters} onChange={changeFilters} cuisines={cuisines} />
      </BottomSheet>
    </section>
  );
}

const pillClass = (active) =>
  `flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-4 py-2 text-sm font-medium shadow-sm transition ${
    active ? "border-brand-500 bg-brand-50 text-brand-700" : "border-stone-300 bg-white text-stone-700 hover:border-stone-500"
  }`;

function FilterBar({ filters, setFilters, openSheet }) {
  const count = filters.quick.length + filters.cuisines.length;
  return (
    // Phones: one swipeable row. Wider: wraps onto more lines if needed.
    <div className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 md:mx-0 md:flex-wrap md:overflow-visible md:px-0">
      <button onClick={openSheet} className={pillClass(count > 0)}>
        Filter
        {count > 0 && <span className="rounded-full bg-brand-500 px-1.5 text-xs text-white">{count}</span>}
        <FilterIcon className="h-4 w-4" />
      </button>
      <SortDropdown filters={filters} setFilters={setFilters} openSheet={openSheet} />
      {QUICK_FILTERS.map((f) => {
        const active = filters.quick.includes(f.id);
        return (
          <button
            key={f.id}
            onClick={() => setFilters({ ...filters, quick: toggleQuickFilter(filters.quick, f.id) })}
            aria-pressed={active}
            className={pillClass(active)}
          >
            {f.label}
            {active && <span aria-hidden="true">✕</span>}
          </button>
        );
      })}
    </div>
  );
}

function SortDropdown({ filters, setFilters, openSheet }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  // Close when clicking anywhere outside the dropdown.
  useEffect(() => {
    if (!open) return;
    const onDown = (event) => ref.current && !ref.current.contains(event.target) && setOpen(false);
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  const current = SORT_OPTIONS.find((o) => o.id === filters.sort);
  return (
    <div ref={ref} className="relative shrink-0">
      <button
        // On phones the pill row scrolls sideways (a dropdown would be clipped), so use the sheet.
        onClick={() => (window.innerWidth < 768 ? openSheet() : setOpen(!open))}
        className={pillClass(filters.sort !== "relevance")}
      >
        {filters.sort === "relevance" ? "Sort by" : current?.label} <Chevron />
      </button>
      {open && (
        <div className="absolute top-full left-0 z-20 mt-2 w-56 rounded-2xl border border-stone-100 bg-white p-2 shadow-xl">
          {SORT_OPTIONS.map((option) => (
            <label key={option.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-stone-50">
              <input
                type="radio"
                name="sort-dropdown"
                className="accent-brand-500"
                checked={filters.sort === option.id}
                onChange={() => {
                  setFilters({ ...filters, sort: option.id });
                  setOpen(false);
                }}
              />
              {option.label}
            </label>
          ))}
        </div>
      )}
    </div>
  );
}

export function LoadingGrid({ count = 6 }) {
  return (
    <div className="@container" aria-busy="true" aria-label="Loading">
      <div className={GRID}>
        {Array.from({ length: count }, (_, i) => (
          <div key={i} className="overflow-hidden rounded-2xl bg-white shadow-sm">
            <div className="aspect-[16/10] animate-pulse bg-stone-200" />
            <div className="m-4 h-4 w-3/4 animate-pulse rounded bg-stone-200" />
            <div className="m-4 h-4 w-1/2 animate-pulse rounded bg-stone-200" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function EmptyState({ emoji = "🍽️", title, children }) {
  return (
    <div className="rounded-2xl bg-white p-8 text-center shadow-sm ring-1 ring-stone-200">
      <div className="text-4xl" aria-hidden="true">
        {emoji}
      </div>
      <p className="mt-2 font-bold">{title}</p>
      {children && <div className="mt-2 text-sm">{children}</div>}
    </div>
  );
}

// Sideways row with ← → buttons from 768px up (phones swipe).
export function Carousel({ title, children }) {
  const ref = useRef(null);
  const scroll = (direction) => ref.current?.scrollBy({ left: direction * ref.current.clientWidth * 0.8, behavior: "smooth" });
  const arrow = "hidden h-9 w-9 items-center justify-center rounded-full bg-stone-200 text-stone-700 hover:bg-stone-300 md:flex";
  return (
    <section className="mt-8">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="text-2xl font-extrabold tracking-tight">{title}</h2>
        <div className="flex gap-2">
          <button onClick={() => scroll(-1)} className={arrow} aria-label="Scroll left">
            ←
          </button>
          <button onClick={() => scroll(1)} className={arrow} aria-label="Scroll right">
            →
          </button>
        </div>
      </div>
      <div ref={ref} className="no-scrollbar -mx-4 flex gap-4 overflow-x-auto scroll-smooth px-4 pb-2 md:mx-0 md:px-0">
        {children}
      </div>
    </section>
  );
}
