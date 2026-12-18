// Filters and sorting for the restaurant list.
// They run in the browser because the list is small (15 mock, ~50 live) and chips should react instantly.
// The backend has already worked out distance, ETA and open/closed for each restaurant.

// Live restaurants new on Swiggy have no rating (null): they count as 0 for filters and sorting.
const ratingOf = (r) => r.rating ?? 0;

export const QUICK_FILTERS = [
  { id: "pure_veg", label: "Pure Veg", emoji: "🌱", test: (r) => r.pure_veg },
  { id: "non_veg", label: "Non-Veg", emoji: "🍗", test: (r) => !r.pure_veg },
  { id: "rating_4", label: "Rating 4.0+", emoji: "⭐", test: (r) => ratingOf(r) >= 4.0 },
  { id: "under_300", label: "Under ₹300", emoji: "💸", test: (r) => r.cost_for_two < 300 },
  { id: "fast", label: "Under 30 min", emoji: "⚡", test: (r) => r.eta_minutes < 30 },
];

// "Pure Veg" and "Non-Veg" together would match nothing, so turning one on turns the other off.
const OPPOSITES = { pure_veg: "non_veg", non_veg: "pure_veg" };

export function toggleQuickFilter(activeIds, id) {
  if (activeIds.includes(id)) return activeIds.filter((x) => x !== id);
  return [...activeIds.filter((x) => x !== OPPOSITES[id]), id];
}

export const SORT_OPTIONS = [
  { id: "relevance", label: "Relevance" },
  { id: "rating", label: "Rating" },
  { id: "delivery_time", label: "Delivery time" },
  { id: "cost", label: "Cost: low to high" },
];

// Relevance = a good rating, nudged by speed: rating × 20 − minutes.
// e.g. 4.6★ in 25 min -> 67, 4.5★ in 48 min -> 42. (Phase 3 will also favour "arrives in time".)
function relevance(r) {
  return ratingOf(r) * 20 - r.eta_minutes;
}

const COMPARE = {
  relevance: (a, b) => relevance(b) - relevance(a),
  rating: (a, b) => ratingOf(b) - ratingOf(a) || b.rating_count - a.rating_count,
  delivery_time: (a, b) => a.eta_minutes - b.eta_minutes,
  cost: (a, b) => a.cost_for_two - b.cost_for_two,
};

/** Every cuisine that appears in the list, A-Z, for the cuisine chips. */
export function allCuisines(restaurants) {
  return [...new Set(restaurants.flatMap((r) => r.cuisines))].sort();
}

/**
 * filters = { quick: ["pure_veg", ...], cuisines: ["Chinese", ...], sort: "rating" }
 * Quick filters must ALL match. Cuisines: ANY selected cuisine matches.
 * Closed restaurants always sink to the bottom, whatever the sort.
 */
export function applyFilters(restaurants, filters) {
  const activeTests = QUICK_FILTERS.filter((f) => filters.quick.includes(f.id));
  const matching = restaurants.filter(
    (r) =>
      activeTests.every((f) => f.test(r)) &&
      (filters.cuisines.length === 0 || r.cuisines.some((c) => filters.cuisines.includes(c))),
  );
  const compare = COMPARE[filters.sort] ?? COMPARE.relevance;
  return [...matching].sort((a, b) => Number(b.is_open) - Number(a.is_open) || compare(a, b));
}
