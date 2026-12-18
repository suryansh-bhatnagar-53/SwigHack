// "Need it by when?" The user's deadline CHOICE: a hostel gate, the next class, a time they
// pick, or none. Only the choice lives here. The backend turns it into real times, minutes
// left and badges using ITS clock (the browser clock is wrong when DEMO_CLOCK is set).
import { createContext, useCallback, useContext, useState } from "react";
import { formatHhmm } from "../lib/format.js";
import { useDeliveryLocation } from "./LocationContext.jsx";

const STORAGE_KEY = "squadsync_need_by"; // remembered across visits
const NO_DEADLINE = { kind: "none" };
const NeedByContext = createContext(null);

// A choice looks like one of:
//   { kind: "none" }   { kind: "gate", spotId: "girls-hostel-b" }   { kind: "class" }
//   { kind: "custom", time: "21:30" }   { kind: "custom", time: "21:00", label: "Hostel curfew" } (a saved time)
function readSavedNeedBy() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) ?? NO_DEADLINE;
  } catch {
    return NO_DEADLINE;
  }
}

/** The choice as extra query parameters for /api/restaurants ("" when there's no deadline). */
export function needByQuery(needBy) {
  if (needBy.kind === "gate") return `&need_by=gate&gate_spot=${encodeURIComponent(needBy.spotId)}`;
  if (needBy.kind === "class") return "&need_by=class";
  if (needBy.kind === "custom") {
    const label = needBy.label ? `&label=${encodeURIComponent(needBy.label)}` : "";
    return `&need_by=custom&by=${encodeURIComponent(needBy.time)}${label}`;
  }
  return "";
}

/** The choice as JSON fields for the cart API (starting, joining, or changing my deadline). */
export function needByBody(needBy) {
  if (needBy.kind === "gate") return { need_by: "gate", gate_spot: needBy.spotId };
  if (needBy.kind === "class") return { need_by: "class" };
  if (needBy.kind === "custom") return { need_by: "custom", by: needBy.time, label: needBy.label ?? null };
  return { need_by: null };
}

/** Short words for the choice, e.g. on the join screen: "Girls Hostel B gate". */
export function describeNeedBy(needBy, campus) {
  if (needBy.kind === "gate") return `${campus?.spots.find((s) => s.id === needBy.spotId)?.name ?? "Hostel"} gate`;
  if (needBy.kind === "class") return "Before my next class";
  if (needBy.kind === "custom") return needBy.label ? `${needBy.label} · ${formatHhmm(needBy.time)}` : `By ${formatHhmm(needBy.time)}`;
  return "No deadline";
}

export function NeedByProvider({ children }) {
  const { campus, nearCampus } = useDeliveryLocation();
  const [savedNeedBy, setSavedNeedBy] = useState(readSavedNeedBy);
  const [pickerOpen, setPickerOpen] = useState(false);
  const closeNeedByPicker = useCallback(() => setPickerOpen(false), []);

  function setNeedBy(next) {
    setSavedNeedBy(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  // A saved hostel that is no longer in campus.json (renamed) means "no deadline", not an error.
  let needBy = savedNeedBy;
  if (needBy.kind === "gate" && campus && !campus.spots.some((s) => s.id === needBy.spotId && s.gate_closes)) {
    needBy = NO_DEADLINE;
  }
  // Far from campus (any city), hostel gates and classes mean nothing: no deadline until the user
  // picks a custom time. The saved choice is kept, so it comes back when the pin is back on campus.
  const campusDeadlinesOff = !nearCampus;
  if (campusDeadlinesOff && (needBy.kind === "gate" || needBy.kind === "class")) {
    needBy = NO_DEADLINE;
  }

  const value = {
    needBy,
    setNeedBy,
    campusDeadlinesOff,
    needByPickerOpen: pickerOpen,
    openNeedByPicker: () => setPickerOpen(true),
    closeNeedByPicker,
  };
  return <NeedByContext.Provider value={value}>{children}</NeedByContext.Provider>;
}

export function useNeedBy() {
  return useContext(NeedByContext);
}
