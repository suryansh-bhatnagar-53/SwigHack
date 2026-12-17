// Behind-the-scenes check (linked from the footer): backend health + campus data.
import { useOutletContext } from "react-router";
import ServerStatusCard from "../components/ServerStatusCard.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";

export default function StatusPage() {
  const { health, healthError, reloadHealth } = useOutletContext();
  const { campus } = useDeliveryLocation();

  return (
    <div className="mx-auto max-w-lg space-y-4">
      <h1 className="text-xl font-extrabold">Server status</h1>
      <ServerStatusCard health={health} error={healthError} onRetry={reloadHealth} />
      {campus && (
        <section className="rounded-2xl bg-white p-4 text-sm shadow-sm ring-1 ring-stone-200">
          <h2 className="font-semibold">🗺️ Campus: {campus.name}</h2>
          <p className="mt-1 text-stone-600">
            Centre {campus.centre.lat}, {campus.centre.lng} · {campus.spots.length} spots ·{" "}
            {campus.class_slots.length} class slots
          </p>
          {campus.is_placeholder_location && (
            <p className="mt-2 text-amber-800">
              ⚠️ Placeholder location. Set the real one with <code>scripts/move_campus.py</code>.
            </p>
          )}
        </section>
      )}
    </div>
  );
}
