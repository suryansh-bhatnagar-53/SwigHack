// Where to deliver. Shared by the header ("Delivering to: ..."), the location picker,
// and every page that lists restaurants. Also holds the campus data (spots, gate times).
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiGet } from "../api/client.js";

const STORAGE_KEY = "squadsync_location"; // remembered across visits
const DeliveryLocationContext = createContext(null);

// A location looks like: { label, lat, lng, spotId, source, note }
//   source: "spot" (picked from the list) | "gps" | "campus_default" (GPS was off campus) | "typed"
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
  // useCallback keeps the same function between renders, so the sheet's Esc listener isn't re-added each time.
  const closePicker = useCallback(() => setPickerOpen(false), []);

  const reloadCampus = useCallback(() => {
    setCampusError("");
    apiGet("/api/campus")
      .then(setCampus)
      .catch((err) => setCampusError(err.message));
  }, []);

  useEffect(() => {
    reloadCampus();
  }, [reloadCampus]);

  function setLocation(next) {
    setSavedLocation(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  // The location the app actually uses (null until campus data has loaded):
  // - nothing chosen yet  -> the campus default spot, so restaurants show straight away;
  // - a campus spot       -> its CURRENT name and coordinates from campus.json (they may have moved);
  // - a typed address     -> the current campus centre;
  // - raw GPS             -> as saved.
  let location = null;
  if (campus) {
    const spot = savedLocation?.spotId && campus.spots.find((s) => s.id === savedLocation.spotId);
    if (spot) {
      location = { ...savedLocation, label: spot.name, lat: spot.lat, lng: spot.lng };
    } else if (savedLocation?.source === "typed") {
      location = { ...savedLocation, lat: campus.centre.lat, lng: campus.centre.lng };
    } else if (savedLocation && !savedLocation.spotId) {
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
    setLocation,
    pickerOpen,
    openPicker: () => setPickerOpen(true),
    closePicker,
  };

  return <DeliveryLocationContext.Provider value={value}>{children}</DeliveryLocationContext.Provider>;
}

// Named useDeliveryLocation (not useLocation) so it doesn't clash with React Router's useLocation.
export function useDeliveryLocation() {
  return useContext(DeliveryLocationContext);
}
