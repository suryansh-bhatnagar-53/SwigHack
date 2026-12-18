// "I'm eating veg": one choice shared by the home/category "Pure Veg" filter and the menu's "Veg only"
// switch. Turn it on anywhere and the restaurant list shows pure-veg places AND every menu opens with
// only veg dishes. Remembered in localStorage; pages on screen follow changes made elsewhere.
import { useCallback, useEffect, useState } from "react";

const KEY = "squadsync_veg_only";
const EVENT = "squadsync-veg-only"; // same-tab changes (the "storage" event only fires in OTHER tabs)

function read() {
  return localStorage.getItem(KEY) === "true";
}

export function useVegOnly() {
  const [vegOnly, setState] = useState(read);

  useEffect(() => {
    const follow = () => setState(read());
    window.addEventListener(EVENT, follow);
    window.addEventListener("storage", follow);
    return () => {
      window.removeEventListener(EVENT, follow);
      window.removeEventListener("storage", follow);
    };
  }, []);

  const setVegOnly = useCallback((next) => {
    localStorage.setItem(KEY, String(next));
    window.dispatchEvent(new Event(EVENT));
  }, []);

  return [vegOnly, setVegOnly];
}
