import { formatCount } from "../../lib/format.js";

// Rating pill: green for 4.0+, amber for 3.5-3.9, grey below. Count is optional.
// No rating (null: new on Swiggy) shows a grey "New" pill.
export default function RatingBadge({ rating, count }) {
  if (rating == null) {
    return <span className="rounded-md bg-stone-200 px-1.5 py-0.5 text-xs font-bold text-stone-600">New</span>;
  }
  const colour = rating >= 4 ? "bg-ok-500" : rating >= 3.5 ? "bg-warn-500" : "bg-stone-400";
  return (
    <span className="inline-flex items-center gap-1">
      <span className={`rounded-md px-1.5 py-0.5 text-xs font-bold text-white ${colour}`}>★ {rating.toFixed(1)}</span>
      {count !== undefined && <span className="text-xs text-stone-500">({formatCount(count)})</span>}
    </span>
  );
}
