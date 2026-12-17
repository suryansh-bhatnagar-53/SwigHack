// The frame around every page: top bar, page content, footer, and (on phones) the bottom nav.
import { useCallback, useEffect, useState } from "react";
import { Outlet } from "react-router";
import { apiGet } from "../../api/client.js";
import LocationPicker from "../discovery/LocationPicker.jsx";
import NeedByPicker from "../discovery/NeedByPicker.jsx";
import BottomNav from "./BottomNav.jsx";
import Footer from "./Footer.jsx";
import TopNav from "./TopNav.jsx";

export default function AppLayout() {
  // Server status is fetched once here and shared: the top bar shows the demo clock,
  // the footer shows the data mode, and pages read it with useOutletContext().
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");

  const loadHealth = useCallback(async () => {
    setHealthError("");
    try {
      setHealth(await apiGet("/api/health"));
    } catch (err) {
      setHealth(null);
      setHealthError(err.message);
    }
  }, []);

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  return (
    // pb-20 leaves room for the fixed bottom nav on phones; md:pb-0 removes it on desktop.
    <div className="flex min-h-dvh flex-col pb-20 md:pb-0">
      <TopNav demoClock={health?.demo_clock} />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-4 md:py-6">
        <Outlet context={{ health, healthError, reloadHealth: loadHealth }} />
      </main>
      <Footer dataMode={health?.data_mode} />
      <BottomNav />
      {/* One of each picker for the whole app; pages open them with openPicker() / openNeedByPicker() */}
      <LocationPicker />
      <NeedByPicker />
    </div>
  );
}
