// "My saved times": deadlines the user names and keeps, like saved addresses ("Hostel curfew 9:00 PM",
// "Lab class 2:00 PM"). Next time, one tap in the "Need it by" picker. Kept in this browser's
// localStorage (each demo window has its own). Only the CHOICE lives here: the backend still works
// out the real time and minutes left (need_by=custom&by=21:00&label=Hostel curfew).
import { useCallback, useEffect, useState } from "react";

const KEY = "squadsync_saved_times";
const EVENT = "squadsync-saved-times";
export const MAX_SAVED_TIMES = 8;
export const LABEL_MAX = 30; // the backend accepts names up to 30 characters

function read() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function write(list) {
  localStorage.setItem(KEY, JSON.stringify(list));
  window.dispatchEvent(new Event(EVENT));
}

/** [{id, label, time: "21:00"}] in the order they were saved, plus add/remove. */
export function useSavedTimes() {
  const [times, setTimes] = useState(read);

  useEffect(() => {
    const follow = () => setTimes(read());
    window.addEventListener(EVENT, follow);
    window.addEventListener("storage", follow);
    return () => {
      window.removeEventListener(EVENT, follow);
      window.removeEventListener("storage", follow);
    };
  }, []);

  /** Save a named time (same name again = update its time). Returns the saved entry. */
  const addTime = useCallback((label, time) => {
    const name = label.trim().replace(/\s+/g, " ").slice(0, LABEL_MAX);
    const others = read().filter((t) => t.label.toLowerCase() !== name.toLowerCase());
    const entry = { id: `${Date.now()}`, label: name, time };
    write([...others, entry].slice(-MAX_SAVED_TIMES));
    return entry;
  }, []);

  const removeTime = useCallback((id) => write(read().filter((t) => t.id !== id)), []);

  return { times, addTime, removeTime };
}
