// Straight-line distance between two points, for display decisions only (e.g. "is the pin near
// campus, so show the campus spots?"). Delivery distances and ETAs are worked out by the backend.
export function distanceKm(a, b) {
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

// Near campus = within campus.outside_campus_km of its centre (the backend uses the same rule).
// Only there do hostel gate / class deadlines and the campus spot chips make sense.
export function isNearCampus(point, campus) {
  if (!point || !campus) return true; // not loaded yet: assume campus, the usual case
  return distanceKm(point, campus.centre) <= campus.outside_campus_km;
}
