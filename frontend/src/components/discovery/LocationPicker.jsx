// "Where should we deliver?" Like food apps: a map with a pin, address search, current location,
// and (near campus) the campus spots as quick picks, so hostel gate deadlines still work.
//
// The browser never calls TomTom: suggestions come from GET /api/geo/search and the pin's name
// from GET /api/geo/reverse (our backend holds the key). If TomTom is off or failing, the map,
// pin and GPS still work: the search box says "Address search unavailable" and the pin is called
// "Pinned location (lat, lng)".
//
// Saved (LocationContext, localStorage): { label, lat, lng, spotId|null, source, note }
//   source: "map" (tap/drag) | "search" (a suggestion) | "gps" | "spot" (a campus spot)
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { apiGet } from "../../api/client.js";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { formatHhmm } from "../../lib/format.js";
import { isNearCampus } from "../../lib/geo.js";
import BottomSheet from "../ui/BottomSheet.jsx";

// The map (Leaflet, ~150 kB) downloads only when someone opens this picker, not on every page load.
const MapPicker = lazy(() => import("./MapPicker.jsx"));

const SEARCH_DELAY_MS = 300; // wait for a pause in typing before asking
const MIN_SEARCH_CHARS = 3;

// Browser geolocation error codes -> friendly, actionable text.
const GPS_ERRORS = {
  1: "Location permission was denied. No problem: search, tap the map or pick a spot.",
  2: "We couldn't find your location right now. Search or tap the map instead.",
  3: "Finding your location took too long. Search or tap the map instead.",
};

export default function LocationPicker() {
  const { campus, location, pickerOpen, closePicker, pickerTarget } = useDeliveryLocation();
  if (!campus || !location) return null;
  return (
    <BottomSheet open={pickerOpen} onClose={closePicker} title={pickerTarget?.title ?? "Where should we deliver?"} wide>
      {/* Mounted only while open, so it starts from the current location (or the squad's spot) each time */}
      {pickerOpen && <PickerBody campus={campus} start={pickerTarget?.start ?? location} onSave={pickerTarget?.onSave} />}
    </BottomSheet>
  );
}

function PickerBody({ campus, start, onSave }) {
  const { setLocation, closePicker } = useDeliveryLocation();
  const [pin, setPin] = useState({ lat: start.lat, lng: start.lng });
  const [flyKey, setFlyKey] = useState(0); // +1 when the pin jumps (search, GPS, spot chip)
  // What this pin is called, and how it was chosen.
  const [place, setPlace] = useState({ label: start.label, spotId: start.spotId ?? null, source: start.source, loading: false, note: "" });
  const [gpsBusy, setGpsBusy] = useState(false);
  const [gpsError, setGpsError] = useState("");
  const labelRequest = useRef(0); // only the newest reverse-geocode answer counts

  // Campus spots are quick picks only near campus (elsewhere hostel gate times mean nothing).
  const nearCampus = isNearCampus(pin, campus);
  const spots = nearCampus ? campus.spots : [];

  /** Move the pin. `how` = "map" | "gps" | "spot" | "search"; label = already known (spot, search). */
  async function movePin(point, how, label = null, spotId = null) {
    setPin(point);
    if (how !== "map") setFlyKey((k) => k + 1);
    if (label) {
      labelRequest.current += 1; // an older reverse answer must not overwrite this label
      setPlace({ label, spotId, source: how, loading: false, note: "" });
      return;
    }
    const request = ++labelRequest.current;
    setPlace((p) => ({ ...p, source: how, spotId: null, loading: true, note: "" }));
    try {
      const answer = await apiGet(`/api/geo/reverse?lat=${point.lat}&lng=${point.lng}`);
      if (request !== labelRequest.current) return;
      setPlace({
        label: answer.label,
        spotId: answer.spot_id,
        source: answer.spot_id ? "spot" : how,
        loading: false,
        note: answer.source === "fallback" ? answer.message : "",
      });
    } catch {
      if (request !== labelRequest.current) return;
      const fallback = `Pinned location (${point.lat.toFixed(4)}, ${point.lng.toFixed(4)})`;
      setPlace({ label: fallback, spotId: null, source: how, loading: false, note: "Couldn't name this spot" });
    }
  }

  function onMapMove(point, how) {
    // Tapping a campus dot on the map = choosing that spot.
    const spot = how === "spot" ? campus.spots.find((s) => s.lat === point.lat && s.lng === point.lng) : null;
    if (spot) movePin(point, "spot", spot.name, spot.id);
    else movePin(point, "map");
  }

  function locateMe() {
    setGpsError("");
    // Browsers only share location on https:// pages or on localhost. A phone opening
    // http://192.168.x.x:5173 on the same Wi-Fi is always refused, so say that clearly.
    if (!window.isSecureContext || !navigator.geolocation) {
      setGpsError("This connection can't share your location (it needs https or localhost). Search or tap the map instead.");
      return;
    }
    setGpsBusy(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setGpsBusy(false);
        movePin({ lat: position.coords.latitude, lng: position.coords.longitude }, "gps");
      },
      (err) => {
        setGpsBusy(false);
        setGpsError(GPS_ERRORS[err.code] ?? GPS_ERRORS[2]);
      },
      { timeout: 10000, maximumAge: 60000 },
    );
  }

  function confirm() {
    const chosen = { label: place.label, lat: pin.lat, lng: pin.lng, spotId: place.spotId, source: place.source, note: "" };
    if (onSave) onSave(chosen); // the squad's spot (host), not my own location
    else setLocation(chosen);
    closePicker();
  }

  return (
    <div>
      <AddressSearch pin={pin} onPick={(result) => movePin({ lat: result.lat, lng: result.lng }, "search", result.label)} />

      <button
        onClick={locateMe}
        disabled={gpsBusy}
        className="mt-3 flex w-full items-center gap-3 rounded-2xl border border-brand-200 bg-brand-50 px-4 py-2.5 text-left font-semibold text-brand-700 hover:bg-brand-100 disabled:opacity-60"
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

      <p className="mt-3 mb-2 text-sm text-stone-500">
        Tap the map or drag the 📍 pin.{spots.length > 0 && " Orange dots are campus spots."}
      </p>
      <Suspense fallback={<div className="h-[32dvh] min-h-[200px] animate-pulse rounded-xl bg-stone-200 md:h-[360px]" />}>
        <MapPicker pin={pin} flyKey={flyKey} spots={spots} onMove={onMapMove} />
      </Suspense>

      {spots.length > 0 && <SpotChips spots={spots} selectedId={place.spotId} onPick={(s) => movePin({ lat: s.lat, lng: s.lng }, "spot", s.name, s.id)} />}

      <div className="sticky bottom-0 -mx-5 mt-3 border-t border-stone-100 bg-white px-5 pt-3">
        <p className="text-sm" aria-live="polite">
          📍 <b>{place.loading ? "Finding the address…" : place.label}</b>
          {place.spotId && <SpotGate spot={campus.spots.find((s) => s.id === place.spotId)} />}
        </p>
        {place.note && <p className="text-xs text-stone-500">{place.note}</p>}
        <button
          onClick={confirm}
          disabled={place.loading}
          className="mt-2 w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600 disabled:opacity-60"
        >
          Deliver here
        </button>
      </div>
    </div>
  );
}

/** Search as you type: 3+ characters, asks after a 300 ms pause, newest answer wins. */
function AddressSearch({ pin, onPick }) {
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState(null); // {available, message, results} for `text`
  const [busy, setBusy] = useState(false);
  const pinRef = useRef(pin);
  pinRef.current = pin; // bias towards where the pin is now, without re-searching on every drag

  const query = text.trim();
  useEffect(() => {
    if (query.length < MIN_SEARCH_CHARS) {
      setAnswer(null);
      return;
    }
    let ignore = false;
    const timer = setTimeout(async () => {
      setBusy(true);
      try {
        const { lat, lng } = pinRef.current;
        const result = await apiGet(`/api/geo/search?q=${encodeURIComponent(query)}&lat=${lat}&lng=${lng}`);
        if (!ignore) setAnswer(result);
      } catch (err) {
        if (!ignore) setAnswer({ available: false, message: `Address search unavailable: ${err.message}`, results: [] });
      } finally {
        if (!ignore) setBusy(false);
      }
    }, SEARCH_DELAY_MS);
    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [query]);

  function pick(result) {
    onPick(result);
    setText("");
    setAnswer(null);
  }

  return (
    <div>
      <label htmlFor="address-search" className="sr-only">
        Search for an address
      </label>
      <input
        id="address-search"
        type="search"
        autoComplete="off"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="🔍 Search for an area, street or building"
        className="w-full rounded-xl border border-stone-300 px-3 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
      />
      {query.length > 0 && query.length < MIN_SEARCH_CHARS && (
        <p className="mt-1 text-xs text-stone-500">Type at least {MIN_SEARCH_CHARS} letters.</p>
      )}
      {busy && !answer && <p className="mt-1 text-xs text-stone-500">Searching…</p>}
      {answer && !answer.available && (
        <p className="mt-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
          {answer.message} You can still tap the map or use your current location.
        </p>
      )}
      {answer?.available && answer.results.length === 0 && <p className="mt-1 text-xs text-stone-500">No places found.</p>}
      {answer?.results.length > 0 && (
        <ul className="mt-1 divide-y divide-stone-100 overflow-hidden rounded-xl ring-1 ring-stone-200">
          {answer.results.map((result) => (
            <li key={`${result.lat},${result.lng},${result.label}`}>
              <button onClick={() => pick(result)} className="w-full px-3 py-2 text-left text-sm hover:bg-stone-50">
                <span className="block font-medium">{result.label}</span>
                {result.detail && <span className="block truncate text-xs text-stone-500">{result.detail}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SpotChips({ spots, selectedId, onPick }) {
  return (
    <div className="mt-3">
      <h3 className="text-xs font-bold tracking-wide text-stone-500 uppercase">Campus spots</h3>
      <div className="no-scrollbar -mx-5 mt-2 flex gap-2 overflow-x-auto px-5 md:flex-wrap">
        {spots.map((spot) => (
          <button
            key={spot.id}
            onClick={() => onPick(spot)}
            aria-pressed={selectedId === spot.id}
            className={`shrink-0 rounded-full border px-3 py-1.5 text-left text-sm ${
              selectedId === spot.id ? "border-brand-500 bg-brand-50 font-semibold text-brand-700" : "border-stone-300 bg-white hover:border-stone-500"
            }`}
          >
            {spot.name}
            {spot.gate_closes && <span className="ml-1 text-xs text-stone-500">· gate {formatHhmm(spot.gate_closes)}</span>}
          </button>
        ))}
      </div>
    </div>
  );
}

function SpotGate({ spot }) {
  if (!spot?.gate_closes) return null;
  return <span className="text-stone-500"> · gate closes {formatHhmm(spot.gate_closes)}</span>;
}
