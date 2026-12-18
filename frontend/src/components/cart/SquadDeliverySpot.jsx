// "Delivering to <spot>" for a squad (lobby and open cart). The food arrives once, at one spot.
// The host can change it with the usual location picker (it saves the SQUAD's spot, not their own
// location) until the cart is locked. If the squad lives in different hostels, the backend sends
// a gentle hint ("Deliver to Main Gate so everyone can collect?") with a one-tap button. Never forced.
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { PinIcon } from "../ui/Icons.jsx";

export default function SquadDeliverySpot({ cart }) {
  const { setSquadDelivery } = useCart();
  const { openSquadPicker } = useDeliveryLocation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canChange = cart.me.can_change_delivery;
  const hint = cart.delivery_hint;

  async function save(place) {
    setBusy(true);
    setError("");
    try {
      await setSquadDelivery(place);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function change() {
    openSquadPicker({
      title: "Where should the squad's food go?",
      start: {
        label: cart.delivery_label,
        lat: cart.delivery_lat,
        lng: cart.delivery_lng,
        spotId: cart.delivery_spot_id,
        source: cart.delivery_spot_id ? "spot" : "map",
      },
      onSave: save,
    });
  }

  return (
    <div className="rounded-2xl bg-white px-4 py-3 shadow-sm ring-1 ring-stone-200">
      <div className="flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
          <PinIcon className="h-5 w-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-stone-800">Delivering to {cart.delivery_label}</p>
          <p className="text-xs text-stone-500">
            One spot for the whole squad. Restaurants and delivery times are checked for it; everyone keeps their own
            deadline.
            {!canChange && !cart.me.is_host && " Only the host can change it."}
          </p>
        </div>
        {canChange && (
          <button
            onClick={change}
            disabled={busy}
            className="shrink-0 rounded-lg border border-stone-300 px-3 py-1.5 text-sm font-semibold hover:border-stone-500 disabled:opacity-50"
          >
            Change
          </button>
        )}
      </div>

      {hint && (
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-900 ring-1 ring-sky-100">
          <p className="min-w-0 flex-1">{hint.message}</p>
          {canChange ? (
            <button
              onClick={() => save({ label: hint.label, lat: hint.lat, lng: hint.lng, spotId: hint.spot_id })}
              disabled={busy}
              className="shrink-0 rounded-lg bg-brand-500 px-3 py-1.5 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
            >
              {busy ? "Saving…" : `Use ${hint.label}`}
            </button>
          ) : (
            <p className="text-xs text-sky-800">Ask {cart.host_name} (the host) to change it.</p>
          )}
        </div>
      )}
      {error && (
        <p className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
