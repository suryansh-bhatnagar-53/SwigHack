// Small display helpers. Pure formatting only: no time maths with the browser clock
// (the backend owns the clock; see backend/app/services/clock.py).

/** 1249 -> "₹1,249" (Indian digit grouping) */
export function formatRupees(amount) {
  return `₹${amount.toLocaleString("en-IN")}`;
}

/**
 * Paise (hundredths of a rupee) -> "₹9.90". The bill shows GST to the paisa.
 * -10 -> "−₹0.10"; with { sign: true }, 10 -> "+₹0.10" (for the Rounding line).
 * Whole-number maths only, so there are no 0.1 + 0.2 floating-point surprises.
 */
export function formatPaise(paise, { sign = false } = {}) {
  const abs = Math.abs(paise);
  const text = `₹${Math.floor(abs / 100).toLocaleString("en-IN")}.${String(abs % 100).padStart(2, "0")}`;
  if (paise < 0) return `−${text}`;
  return sign ? `+${text}` : text;
}

/** 860 -> "860", 1240 -> "1.2k+", 3000 -> "3k+" */
export function formatCount(count) {
  if (count < 1000) return String(count);
  return `${(count / 1000).toFixed(1).replace(/\.0$/, "")}k+`;
}

/** 2.4 -> "~2.4 km". Mock: our road estimate. Live: Swiggy's distance, which it rounds. So "about". */
export function formatKm(km) {
  return km == null ? "" : `~${km} km`; // null: unknown (a live restaurant we only know from its menu)
}

/** "22:00" -> "10:00 PM" (for fixed times like hostel gate closing) */
export function formatHhmm(hhmm) {
  const [hour, minute] = hhmm.split(":").map(Number);
  const suffix = hour >= 12 ? "PM" : "AM";
  const hour12 = hour % 12 || 12;
  return `${hour12}:${String(minute).padStart(2, "0")} ${suffix}`;
}
