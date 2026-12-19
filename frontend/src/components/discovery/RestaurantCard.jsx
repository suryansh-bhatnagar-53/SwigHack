// One restaurant as a photo card: a big photo (mock: the outlet itself when we have one, so you can
// judge the place; Swiggy: its food category's photo, never Swiggy's images), name + rating over it,
// a small round photo of the signature dish, then cuisines, cost, distance, ETA and the
// 🟢/🟠/🔴 "arrives in time?" badge. Closed or 🔴 restaurants are faded but still open their menu.
import { Link } from "react-router";
import { formatKm, formatRupees } from "../../lib/format.js";
import { placePhotos, restaurantPhoto } from "../../lib/photos.js";
import { useCategories } from "../../lib/useCategories.js";
import FoodImage from "../ui/FoodImage.jsx";
import VegDot from "../ui/VegDot.jsx";
import DeadlineBadge from "./DeadlineBadge.jsx";
import { StarIcon } from "./RatingBadge.jsx";
import { ClockIcon } from "../ui/Icons.jsx";

// photo: the list's pick (lib/photos.js restaurantPhotosInOrder, so neighbours differ); else worked out here.
export default function RestaurantCard({ restaurant: r, photo, className = "" }) {
  const categories = useCategories();
  const dishPhoto = photo !== undefined ? photo : restaurantPhoto(r, categories);
  const outletPhoto = placePhotos(r)[0]?.src;
  const faded = !r.is_open || r.badge === "late";

  return (
    <Link
      to={`/restaurant/${r.id}`}
      className={`group block overflow-hidden rounded-2xl border border-stone-100 bg-white shadow-sm transition hover:shadow-lg ${
        faded ? "opacity-60" : ""
      } ${className}`}
    >
      <div className="relative aspect-[16/10] overflow-hidden">
        <FoodImage
          src={outletPhoto || dishPhoto}
          emoji={r.emoji}
          alt={outletPhoto ? `${r.name} outlet` : r.name}
          seed={r.id}
          className={`h-full w-full transition duration-300 group-hover:scale-105 ${r.is_open ? "" : "grayscale"}`}
        />
        <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-black/85 via-black/30 to-transparent" />

        {/* Signature dish bubble, only when the big photo is the outlet */}
        {outletPhoto && (
          <FoodImage
            src={dishPhoto}
            emoji={r.emoji}
            alt={`${r.name} signature dish`}
            seed={r.id}
            emojiSize="text-2xl"
            className="absolute top-3 right-3 h-14 w-14 rounded-full shadow-md ring-2 ring-white"
          />
        )}
        {!r.is_open && (
          // Swiggy says "closed" but not when it opens, so opens_at_label may be missing.
          <span className="absolute top-3 left-3 rounded-full bg-black/70 px-2.5 py-1 text-xs font-bold text-white">
            Closed now{r.opens_at_label ? ` · opens ${r.opens_at_label}` : ""}
          </span>
        )}

        <div className="absolute inset-x-4 bottom-3 flex items-end justify-between gap-2">
          <h3 className="truncate text-xl font-extrabold text-white drop-shadow">{r.name}</h3>
          <span className="flex shrink-0 items-center gap-1 font-bold text-white">
            <StarIcon rating={r.rating} />
            {r.rating == null ? "New" : r.rating.toFixed(1)}
          </span>
        </div>
      </div>

      <div className="space-y-1 p-4 text-sm text-stone-600">
        <p className="flex justify-between gap-2">
          <span className="truncate">{r.cuisines.join(" • ")}</span>
          <span className="shrink-0">{formatRupees(r.cost_for_two)} for two</span>
        </p>
        {(r.locality || r.distance_km != null) && (
          <p className="flex justify-between gap-2">
            <span className="truncate">{r.locality}</span>
            <span className="shrink-0">{formatKm(r.distance_km)}</span>
          </p>
        )}
        <p className="flex flex-wrap items-center gap-x-2 font-semibold text-stone-800">
          <span className="inline-flex items-center gap-1">
            <ClockIcon className="h-4 w-4 text-stone-500" /> {r.eta_label}
          </span>
          {r.pure_veg && (
            <span className="inline-flex items-center gap-1 font-medium text-green-700">
              <VegDot isVeg size={14} /> Pure Veg
            </span>
          )}
        </p>
        {r.is_open && r.offer && <p className="truncate font-semibold text-brand-600">🏷️ {r.offer}</p>}
        {/* Closed restaurants already say so on the photo, so their "🔴 Closed now" badge would repeat it. */}
        {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1" />}
      </div>
    </Link>
  );
}
