// Behind-the-scenes check (linked from the footer): backend health + campus data.
import { useState } from "react";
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
      <ResetBrowserSettings />
    </div>
  );
}

/** Demo recording (Phase 7): each browser window keeps its own settings in localStorage (login,
 * delivery location, need-by, saved times, VEG, filters). This wipes OUR keys in THIS window only,
 * so it starts like a first visit. Two taps, so it can't happen by accident. */
function ResetBrowserSettings() {
  const [sure, setSure] = useState(false);

  function reset() {
    for (const store of [localStorage, sessionStorage]) {
      for (const key of Object.keys(store)) if (key.startsWith("squadsync")) store.removeItem(key);
    }
    window.location.assign("/"); // a fresh start: every context reads the (now empty) settings again
  }

  return (
    <section className="rounded-2xl bg-white p-4 text-sm shadow-sm ring-1 ring-stone-200">
      <h2 className="font-semibold">This browser's demo settings</h2>
      <p className="mt-1 text-stone-600">
        Login, delivery location, need-by, saved times, VEG and filters are saved in this window only. After{" "}
        <code>scripts/reset_demo.py</code>, reset them so this window starts like a first visit (you'll log in again).
      </p>
      {sure ? (
        <div className="mt-3 flex flex-wrap gap-2">
          <button onClick={reset} className="rounded-lg bg-red-600 px-3 py-1.5 font-semibold text-white hover:bg-red-700">
            Yes, reset this browser
          </button>
          <button onClick={() => setSure(false)} className="rounded-lg border border-stone-300 px-3 py-1.5 font-semibold">
            Keep them
          </button>
        </div>
      ) : (
        <button onClick={() => setSure(true)} className="mt-3 font-semibold text-brand-600 hover:underline">
          Reset this browser's demo settings
        </button>
      )}
    </section>
  );
}
