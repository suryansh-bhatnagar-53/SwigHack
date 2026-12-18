// Where the restaurants on this page come from (the backend sends data_source with every list
// and menu): real Swiggy data right now, Swiggy data recorded earlier, or our fictional mock data.
const SOURCES = {
  live: { label: "Live Swiggy data", dot: "bg-ok-500", style: "bg-green-50 text-green-800 ring-green-200" },
  replay: { label: "Replay · recorded Swiggy data", dot: "bg-warn-500", style: "bg-amber-50 text-amber-800 ring-amber-200" },
  mock: { label: "Mock data", dot: "bg-stone-400", style: "bg-stone-100 text-stone-600 ring-stone-200" },
};

export default function DataSourceBadge({ source, className = "" }) {
  const info = SOURCES[source];
  if (!info) return null;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-bold ring-1 ${info.style} ${className}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${info.dot}`} aria-hidden="true" />
      {info.label}
    </span>
  );
}
