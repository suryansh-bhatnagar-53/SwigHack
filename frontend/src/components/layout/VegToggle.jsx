// "VEG" switch in the top bar, next to "Delivering to". Same choice as the "Pure Veg" filter and the
// menu's "Veg only" switch (lib/useVegOnly.js): on = only pure-veg restaurants and veg dishes.
// Our own design: the FSSAI veg mark (a public symbol) + a green switch.
import { useVegOnly } from "../../lib/useVegOnly.js";
import VegDot from "../ui/VegDot.jsx";

export default function VegToggle() {
  const [vegOnly, setVegOnly] = useVegOnly();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={vegOnly}
      onClick={() => setVegOnly(!vegOnly)}
      title={vegOnly ? "Showing veg only: tap to show everything" : "Show only veg restaurants and dishes"}
      className={`flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-1 text-xs font-bold tracking-wide transition-colors md:px-2.5 md:py-1.5 ${
        vegOnly ? "border-green-300 bg-green-50 text-green-800" : "border-stone-200 text-stone-600 hover:border-stone-400"
      }`}
    >
      <VegDot isVeg size={14} />
      <span className="hidden sm:inline">VEG</span>
      <span
        className={`relative inline-block h-4 w-7 rounded-full transition-colors ${vegOnly ? "bg-green-600" : "bg-stone-300"}`}
        aria-hidden="true"
      >
        <span
          className={`absolute top-0.5 h-3 w-3 rounded-full bg-white shadow transition-[left] ${vegOnly ? "left-3.5" : "left-0.5"}`}
        />
      </span>
    </button>
  );
}
