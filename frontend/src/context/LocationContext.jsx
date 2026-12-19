// Where to deliver. Shared by the header ("Delivering to: ..."), the location picker,
// and every page that lists restaurants. Also holds the campus data (spots, gate times).
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiGet } from "../api/client.js";
import { askWhileStarting } from "../lib/whileStarting.js";
import { isNearCampus } from "../lib/geo.js";

const STORAGE_KEY = "squadsync_location"; // remembered across visits
const DeliveryLocationContext = createContext(null);

// A location looks like: { label, lat, lng, spotId, source, note }
//   source: "map" (pin tapped/dragged) | "search" (an address suggestion) | "gps" | "spot" (a campus spot)
//   spotId: set when the pin is at a campus spot (within nearby_spot_m), so its gate deadline works.
// Chosen in components/discovery/LocationPicker.jsx.
export function spotToLocation(spot) {
  return { label: spot.name, lat: spot.lat, lng: spot.lng, spotId: spot.id, source: "spot", note: "" };
}

function readSavedLocation() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY));
  } catch {
    return null;
  }
}

export function LocationProvider({ children }) {
  const [campus, setCampus] = useState(null);
  const [campusError, setCampusError] = useState("");
  const [savedLocation, setSavedLocation] = useState(readSavedLocation);
  const [pickerOpen, setPickerOpen] = useState(false);
  // null = the picker sets MY location. A squad target ({title, start, onSave}) = the host picks the
  // squad's delivery spot instead (components/cart/SquadDeliverySpot.jsx); my own location stays.
  const [pickerTarget, setPickerTarget] = useState(null);
  // useCallback keeps the same function between renders, so the sheet's Esc listener isn't re-added each time.
  const closePicker = useCallback(() => {
    setPickerOpen(false);
    setPickerTarget(null);
  }, []);

  // While the backend is still starting, ask again every 2 s for up to 30 s before showing the error
  // (lib/whileStarting.js). Returns stop(), used by the effect below.
  const reloadCampus = useCallback(() => {
    setCampusError("");
    return askWhileStarting(() => apiGet("/api/campus"), setCampus, (err) => setCampusError(err.message));
  }, []);

  useEffect(() => reloadCampus(), [reloadCampus]);

  function setLocation(next) {
    setSavedLocation(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  // The location the app actually uses (null until campus data has loaded):
  // - nothing chosen yet  -> the campus default spot, so restaurants show straight away;
  // - a campus spot       -> its CURRENT name and coordinates from campus.json (they may have moved);
  // - a map pin / search result / GPS -> as saved;
  // - an old "typed" address (before the map picker existed, it had no coordinates) -> the default spot.
  let location = null;
  if (campus) {
    const spot = savedLocation?.spotId && campus.spots.find((s) => s.id === savedLocation.spotId);
    if (spot) {
      location = { ...savedLocation, label: spot.name, lat: spot.lat, lng: spot.lng };
    } else if (savedLocation && !savedLocation.spotId && savedLocation.source !== "typed") {
      location = savedLocation;
    } else {
      location = spotToLocation(campus.spots.find((s) => s.id === campus.default_spot_id));
    }
  }

  const value = {
    campus,
    campusError,
    reloadCampus,
    location,
    nearCampus: isNearCampus(location, campus), // false far away: no gate/class deadlines, no spot chips
    setLocation,
    pickerOpen,
    openPicker: () => {
      setPickerTarget(null);
      setPickerOpen(true);
    },
    pickerTarget,
    openSquadPicker: (target) => {
      setPickerTarget(target);
      setPickerOpen(true);
    },
    closePicker,
  };

  return <DeliveryLocationContext.Provider value={value}>{children}</DeliveryLocationContext.Provider>;
}

// Named useDeliveryLocation (not useLocation) so it doesn't clash with React Router's useLocation.
export function useDeliveryLocation() {
  return useContext(DeliveryLocationContext);
}
