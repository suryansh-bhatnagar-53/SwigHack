// Where the delivery minutes come from (UI Step 4), drawn from the backend's NUMBERS:
//   [cooking] 15 min cooking + [scooter] 12 min ride (+3 traffic) + [bag] 5 min handover
//   Live traffic (TomTom) · ≈ 35 min. Deadlines use 40 min, the slow end of 35–40 min.
// We only add the parts up on screen as words; every number and the second line come from the
// backend (mock restaurants only). Swiggy's ETA is a single number, so for Swiggy restaurants we
// just say it is Swiggy's estimate.
import { ChefIcon, ClockIcon, HandoverIcon, ScooterIcon, TrafficIcon } from "../ui/Icons.jsx";

function Part({ Icon, children }) {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap">
      <Icon className="h-3.5 w-3.5 shrink-0 text-stone-400" />
      {children}
    </span>
  );
}

export default function EtaBreakdown({ breakdown, className = "" }) {
  if (!breakdown) {
    return (
      <p className={`flex items-center gap-1 text-xs text-stone-500 ${className}`}>
        <ClockIcon className="h-3.5 w-3.5 shrink-0 text-stone-400" /> Swiggy's estimate (cooking and ride together)
      </p>
    );
  }
  const plus = <span className="text-stone-400">+</span>;
  return (
    <div className={`text-xs text-stone-600 ${className}`}>
      <p className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 font-medium">
        <Part Icon={ChefIcon}>~{breakdown.cooking_min} min cooking</Part>
        {plus}
        <Part Icon={ScooterIcon}>
          ~{breakdown.ride_min} min ride
          {breakdown.traffic_min > 0 && <span className="text-amber-700"> (+{breakdown.traffic_min} min traffic)</span>}
        </Part>
        {plus}
        <Part Icon={HandoverIcon}>{breakdown.handover_min} min handover</Part>
      </p>
      <p className="mt-0.5 flex flex-wrap items-center gap-1 text-stone-500">
        {breakdown.live_traffic && <TrafficIcon className="h-3.5 w-3.5 shrink-0 text-green-700" />}
        {breakdown.traffic_label} · {breakdown.total_label}
      </p>
    </div>
  );
}
