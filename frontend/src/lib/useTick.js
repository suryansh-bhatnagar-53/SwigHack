// A number that goes up every `ms` milliseconds. Pages put it in their fetch effect so they
// ask the backend again every minute: badges, "min left" and open/closed then follow the
// SERVER clock on a page left open. We never work out times from the browser clock.
import { useEffect, useState } from "react";

export const REFRESH_MS = 60_000;

export function useTick(ms = REFRESH_MS) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), ms);
    return () => clearInterval(id);
  }, [ms]);
  return tick;
}
