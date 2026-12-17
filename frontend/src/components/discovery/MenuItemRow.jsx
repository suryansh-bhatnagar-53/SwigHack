// One dish on a restaurant menu.
import { formatRupees } from "../../lib/format.js";
import VegDot from "../ui/VegDot.jsx";

export default function MenuItemRow({ item }) {
  return (
    <div className="flex gap-4 border-b border-stone-100 py-4 last:border-0">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <VegDot isVeg={item.is_veg} />
          {item.bestseller && <span className="text-xs font-bold text-brand-600">★ Bestseller</span>}
        </div>
        <h3 className="mt-1 font-semibold text-stone-800">{item.name}</h3>
        <p className="text-sm font-semibold">{formatRupees(item.price)}</p>
        {item.description && <p className="mt-1 text-sm text-stone-500">{item.description}</p>}
      </div>

      <div className="flex w-24 shrink-0 flex-col items-center">
        <div className="grid h-20 w-24 place-items-center rounded-xl bg-brand-50 text-4xl" aria-hidden="true">
          {item.emoji}
        </div>
        {/* Adding to a cart arrives in Phase 4 */}
        <button
          disabled
          title="The cart arrives in Phase 4"
          className="-mt-4 rounded-lg border border-stone-200 bg-white px-6 py-1.5 text-sm font-extrabold text-brand-600 shadow-sm disabled:cursor-not-allowed disabled:opacity-70"
        >
          ADD
        </button>
      </div>
    </div>
  );
}
