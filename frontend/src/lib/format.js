// Small display helpers. Pure formatting only: no time maths with the browser clock
// (the backend owns the clock; see backend/app/services/clock.py).

/** 1249 -> "₹1,249" (Indian digit grouping) */
export function formatRupees(amount) {
  return `₹${amount.toLocaleString("en-IN")}`;
}

/** 860 -> "860", 1240 -> "1.2k+", 3000 -> "3k+" */
export function formatCount(count) {
  if (count < 1000) return String(count);
  return `${(count / 1000).toFixed(1).replace(/\.0$/, "")}k+`;
}

/** 2.4 -> "~2.4 km". The backend sends an estimated ROAD distance, so we say "about". */
export function formatKm(km) {
  return `~${km} km`;
}

/** "22:00" -> "10:00 PM" (for fixed times like hostel gate closing) */
export function formatHhmm(hhmm) {
  const [hour, minute] = hhmm.split(":").map(Number);
  const suffix = hour >= 12 ? "PM" : "AM";
  const hour12 = hour % 12 || 12;
  return `${hour12}:${String(minute).padStart(2, "0")} ${suffix}`;
}
