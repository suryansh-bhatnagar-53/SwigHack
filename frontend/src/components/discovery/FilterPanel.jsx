// Sort + filters. The same panel is the left sidebar on desktop and the "Sort & filter" sheet on phones.
import { QUICK_FILTERS, SORT_OPTIONS, toggleQuickFilter } from "../../lib/filters.js";
import Chip from "../ui/Chip.jsx";

export default function FilterPanel({ filters, onChange, cuisines }) {
  const activeCount = filters.quick.length + filters.cuisines.length;

  function toggleCuisine(cuisine) {
    const next = filters.cuisines.includes(cuisine)
      ? filters.cuisines.filter((c) => c !== cuisine)
      : [...filters.cuisines, cuisine];
    onChange({ ...filters, cuisines: next });
  }

  return (
    <div className="space-y-5">
      <fieldset>
        <legend className="text-xs font-bold uppercase tracking-wide text-stone-500">Sort by</legend>
        <div className="mt-2 space-y-0.5">
          {SORT_OPTIONS.map((option) => (
            <label
              key={option.id}
              className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-stone-100"
            >
              <input
                type="radio"
                name="sort"
                checked={filters.sort === option.id}
                onChange={() => onChange({ ...filters, sort: option.id })}
                className="accent-brand-500"
              />
              {option.label}
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <h3 className="text-xs font-bold uppercase tracking-wide text-stone-500">Filters</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {QUICK_FILTERS.map((f) => (
            <Chip
              key={f.id}
              active={filters.quick.includes(f.id)}
              onClick={() => onChange({ ...filters, quick: toggleQuickFilter(filters.quick, f.id) })}
            >
              {f.emoji} {f.label}
            </Chip>
          ))}
        </div>
      </div>

      <div>
        <h3 className="text-xs font-bold uppercase tracking-wide text-stone-500">Cuisines</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {cuisines.map((cuisine) => (
            <Chip key={cuisine} active={filters.cuisines.includes(cuisine)} onClick={() => toggleCuisine(cuisine)}>
              {cuisine}
            </Chip>
          ))}
        </div>
      </div>

      {activeCount > 0 && (
        <button
          onClick={() => onChange({ ...filters, quick: [], cuisines: [] })}
          className="text-sm font-semibold text-brand-600 hover:underline"
        >
          Clear all filters ({activeCount})
        </button>
      )}
    </div>
  );
}
