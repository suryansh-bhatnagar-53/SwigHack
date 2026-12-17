// Home. Phase 1: the responsive page frame + backend health check.
// Phase 2 fills the columns: filters (left), restaurant list (centre), squad/cart (right).
import { useOutletContext } from "react-router";
import ServerStatusCard from "../components/ServerStatusCard.jsx";

function Placeholder({ title, phase, children }) {
  return (
    <div className="rounded-2xl border-2 border-dashed border-stone-300 p-4 text-sm text-stone-500">
      <p className="font-semibold text-stone-600">{title}</p>
      <p className="mt-1">{children}</p>
      <span className="mt-2 inline-block rounded-full bg-stone-200 px-2 py-0.5 text-xs font-medium">
        Phase {phase}
      </span>
    </div>
  );
}

export default function HomePage() {
  const { health, healthError, reloadHealth } = useOutletContext();

  return (
    // Phones: one column. md (768px+): filters | list. lg (1024px+): filters | list | squad & cart.
    // (Three columns at 768px would squeeze the list too much, so the right panel waits for lg.)
    <div className="grid gap-4 md:grid-cols-[200px_1fr] lg:grid-cols-[220px_1fr_300px]">
      <aside className="hidden md:block">
        <Placeholder title="Filters" phase={2}>
          Pure Veg, Rating 4.0+, Under ₹300, Fast delivery, cuisines.
        </Placeholder>
      </aside>

      <section className="min-w-0 space-y-4">
        <div className="rounded-2xl bg-linear-to-br from-brand-500 to-brand-700 p-5 text-white shadow-sm">
          <h1 className="text-2xl font-extrabold">Hungry, squad? 🍕</h1>
          <p className="mt-1 text-sm text-brand-100">
            Order together, split the bill fairly, and beat the hostel gate.
          </p>
        </div>

        <ServerStatusCard health={health} error={healthError} onRetry={reloadHealth} />

        <Placeholder title="Restaurants near you" phase={2}>
          Distance, delivery time, ratings, and badges like “Arrives 9:32 PM · 28 min before gate closes”.
        </Placeholder>
      </section>

      <aside className="hidden lg:block">
        <Placeholder title="Your squad & cart" phase={4}>
          Group members, who added what, and per-person totals, updating live.
        </Placeholder>
      </aside>
    </div>
  );
}
