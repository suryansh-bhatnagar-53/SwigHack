import { formatCount } from "../../lib/format.js";

// Rating pill: green for 4.0+, amber for 3.5-3.9, grey below. Count is optional.
// No rating (null: new on Swiggy) shows a grey "New" pill.
export default function RatingBadge({ rating, count }) {
  if (rating == null) {
    return <span className="rounded-md bg-stone-200 px-1.5 py-0.5 text-xs font-bold text-stone-600">New</span>;
  }
  const colour = rating >= 4 ? "bg-green-600" : rating >= 3.5 ? "bg-amber-500" : "bg-stone-500";
  return (
    <span className="inline-flex items-center gap-1 text-sm">
      <span className={`rounded-md px-1.5 py-0.5 text-xs font-bold text-white ${colour}`}>★ {rating.toFixed(1)}</span>
      {count !== undefined && <span className="text-xs text-stone-500">({formatCount(count)} ratings)</span>}
    </span>
  );
}

// Round green/amber/grey star, used on the photo cards (white text over a photo).
export function StarIcon({ rating, size = 18 }) {
  const colour = rating == null ? "#8a8a8a" : rating >= 4 ? "#1a8f3c" : rating >= 3.5 ? "#d68a00" : "#8a8a8a";
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" aria-hidden="true" className="shrink-0">
      <circle cx="10" cy="10" r="10" fill={colour} />
      <path d="M10 4.5l1.6 3.4 3.7.4-2.8 2.5.8 3.7L10 12.6l-3.3 1.9.8-3.7-2.8-2.5 3.7-.4z" fill="#fff" />
    </svg>
  );
}
