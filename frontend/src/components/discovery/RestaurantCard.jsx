// One restaurant in the list. Closed restaurants are faded and say when they open.
// With a deadline set, open restaurants also show a 🟢/🟠/🔴 "arrives in time?" badge.
import { Link } from "react-router";
import { formatKm, formatRupees } from "../../lib/format.js";
import DeadlineBadge from "./DeadlineBadge.jsx";
import RatingBadge from "./RatingBadge.jsx";

export default function RestaurantCard({ restaurant: r }) {
  return (
    <Link
      to={`/restaurant/${r.id}`}
      className={`flex gap-3 rounded-2xl bg-white p-3 shadow-sm ring-1 ring-stone-200 transition hover:shadow-md hover:ring-brand-200 ${
        r.is_open ? "" : "opacity-70"
      }`}
    >
      <div
        className={`grid h-20 w-20 shrink-0 place-items-center rounded-xl bg-brand-50 text-4xl sm:h-24 sm:w-24 sm:text-5xl ${
          r.is_open ? "" : "grayscale"
        }`}
        aria-hidden="true"
      >
        {r.emoji}
      </div>

      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="line-clamp-2 text-base leading-snug font-bold">{r.name}</h3>
          {r.pure_veg && (
            <span className="shrink-0 rounded-md bg-green-50 px-1.5 py-0.5 text-[10px] font-bold text-ok-500 ring-1 ring-green-200">
              PURE VEG
            </span>
          )}
        </div>

        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <RatingBadge rating={r.rating} count={r.rating_count} />
          <span className="font-semibold text-stone-700">🕒 {r.eta_label}</span>
        </div>

        <p className="mt-1 truncate text-sm text-stone-500">{r.cuisines.join(", ")}</p>
        <p className="truncate text-sm text-stone-500">
          {[formatKm(r.distance_km), `${formatRupees(r.cost_for_two)} for two`, r.locality].filter(Boolean).join(" · ")}
        </p>

        {r.is_open ? (
          r.offer && <p className="mt-1 truncate text-sm font-semibold text-brand-600">🏷️ {r.offer}</p>
        ) : (
          // Swiggy data says "closed" but not when it opens, so opens_at_label may be missing.
          <p className="mt-1 text-sm font-semibold text-late-500">
            Closed now{r.opens_at_label ? ` · opens ${r.opens_at_label}` : ""}
          </p>
        )}
        {/* Closed restaurants already say so above, so their "🔴 Closed now" badge would repeat it. */}
        {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1.5" />}
      </div>
    </Link>
  );
}
