// "Where should we deliver?" Three ways: GPS, a campus spot, or a typed address.
import { useState } from "react";
import { apiGet } from "../../api/client.js";
import { spotToLocation, useDeliveryLocation } from "../../context/LocationContext.jsx";
import { formatHhmm } from "../../lib/format.js";
import BottomSheet from "../ui/BottomSheet.jsx";

const SPOT_EMOJI = { boys_hostel: "🏠", girls_hostel: "🏠", academic: "🏫", gate: "🚪", other: "📍" };

// Browser geolocation error codes -> friendly, actionable text.
const GPS_ERRORS = {
  1: "Location permission was denied. No problem: pick your spot below.",
  2: "We couldn't find your location right now. Pick your spot below.",
  3: "Finding your location took too long. Pick your spot below.",
};

export default function LocationPicker() {
  const { campus, location, setLocation, pickerOpen, closePicker } = useDeliveryLocation();
  const [gpsBusy, setGpsBusy] = useState(false);
  const [gpsError, setGpsError] = useState("");
  const [typedAddress, setTypedAddress] = useState("");

  if (!campus) return null;

  function choose(next) {
    setLocation(next);
    setGpsError("");
    closePicker();
  }

  function locateMe() {
    setGpsError("");
    // Browsers only share location on https:// pages or on localhost. A phone opening
    // http://192.168.x.x:5173 on the same Wi-Fi is always refused, so say that clearly.
    if (!window.isSecureContext || !navigator.geolocation) {
      setGpsError("This connection can't share your location (it needs https or localhost). Pick your spot below.");
      return;
    }
    setGpsBusy(true);
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          const { latitude, longitude } = position.coords;
          // The backend decides: on campus? near a hostel? or too far away (use the default spot)?
          const resolved = await apiGet(`/api/location/resolve?lat=${latitude}&lng=${longitude}`);
          choose({
            label: resolved.label,
            lat: resolved.lat,
            lng: resolved.lng,
            spotId: resolved.spot_id,
            source: resolved.source,
            note: resolved.note ?? "",
          });
        } catch (err) {
          setGpsError(err.message);
        } finally {
          setGpsBusy(false);
        }
      },
      (err) => {
        setGpsBusy(false);
        setGpsError(GPS_ERRORS[err.code] ?? GPS_ERRORS[2]);
      },
      { timeout: 10000, maximumAge: 60000 },
    );
  }

  function submitTypedAddress(event) {
    event.preventDefault();
    const text = typedAddress.trim();
    if (!text) return;
    // We don't look addresses up on a map; delivery time uses the campus centre instead.
    choose({ label: text, lat: campus.centre.lat, lng: campus.centre.lng, spotId: null, source: "typed", note: "" });
    setTypedAddress("");
  }

  const hostels = campus.spots.filter((s) => s.type.endsWith("hostel"));
  const otherSpots = campus.spots.filter((s) => !s.type.endsWith("hostel"));
  const pickSpot = (spot) => choose(spotToLocation(spot));

  return (
    <BottomSheet open={pickerOpen} onClose={closePicker} title="Where should we deliver?">
      {campus.is_placeholder_location && (
        <p className="mb-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">
          ⚠️ The campus map uses placeholder coordinates for now.
        </p>
      )}

      <button
        onClick={locateMe}
        disabled={gpsBusy}
        className="flex w-full items-center gap-3 rounded-2xl border border-brand-200 bg-brand-50 px-4 py-3 text-left font-semibold text-brand-700 hover:bg-brand-100 disabled:opacity-60"
      >
        <span className="text-xl" aria-hidden="true">
          🎯
        </span>
        {gpsBusy ? "Finding you…" : "Use my current location"}
      </button>
      {gpsError && (
        <p className="mt-2 text-sm text-late-500" role="alert">
          {gpsError}
        </p>
      )}

      <SpotGroup title="Hostels" spots={hostels} selectedId={location?.spotId} onPick={pickSpot} />
      <SpotGroup title="Around campus" spots={otherSpots} selectedId={location?.spotId} onPick={pickSpot} />

      <form onSubmit={submitTypedAddress} className="mt-5">
        <label htmlFor="typed-address" className="text-sm font-semibold text-stone-700">
          Or type an address
        </label>
        <div className="mt-1 flex gap-2">
          <input
            id="typed-address"
            value={typedAddress}
            onChange={(e) => setTypedAddress(e.target.value)}
            placeholder="e.g. Room 214, Sai Hostel (Boys)"
            className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!typedAddress.trim()}
            className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            Use
          </button>
        </div>
        <p className="mt-1 text-xs text-stone-500">Delivery times will use the campus centre.</p>
      </form>
    </BottomSheet>
  );
}

function SpotGroup({ title, spots, selectedId, onPick }) {
  return (
    <div className="mt-5">
      <h3 className="text-xs font-bold uppercase tracking-wide text-stone-500">{title}</h3>
      <ul className="mt-2 divide-y divide-stone-100 overflow-hidden rounded-2xl ring-1 ring-stone-200">
        {spots.map((spot) => (
          <li key={spot.id}>
            <button
              onClick={() => onPick(spot)}
              className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-stone-50"
            >
              <span className="text-xl" aria-hidden="true">
                {SPOT_EMOJI[spot.type] ?? "📍"}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block font-medium">{spot.name}</span>
                {spot.gate_closes && (
                  <span className="block text-xs text-stone-500">Gate closes {formatHhmm(spot.gate_closes)}</span>
                )}
              </span>
              {selectedId === spot.id && <span className="font-bold text-brand-600">✓</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
