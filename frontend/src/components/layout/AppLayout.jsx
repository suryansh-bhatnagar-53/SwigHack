// The frame around every page: top bar, page content, footer, and (on phones) the bottom nav.
import { useCallback, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router";
import { apiGet } from "../../api/client.js";
import { useCart } from "../../context/CartContext.jsx";
import SwitchCartDialog from "../cart/SwitchCartDialog.jsx";
import ViewCartBar from "../cart/ViewCartBar.jsx";
import LocationPicker from "../discovery/LocationPicker.jsx";
import NeedByPicker from "../discovery/NeedByPicker.jsx";
import LiveOrderBar from "../order/LiveOrderBar.jsx";
import BottomNav from "./BottomNav.jsx";
import Footer from "./Footer.jsx";
import TopNav from "./TopNav.jsx";

export default function AppLayout() {
  // Server status is fetched once here and shared: the top bar shows the demo clock,
  // the footer shows the data mode, and pages read it with useOutletContext().
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");
  const { pathname } = useLocation();
  const { cart, liveOrder } = useCart();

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

  // Phones: the "View cart" bar on the pages where you add dishes (not on the cart itself).
  const showCartBar = (pathname === "/" || pathname.startsWith("/restaurant/")) && cart?.item_count > 0;
  // Phase 6: "🛵 Order on the way" on every page, except that order's own tracking page.
  const showOrderBar = liveOrder != null && pathname !== `/orders/${liveOrder.id}`;
  const phoneBars = (showCartBar ? 1 : 0) + (showOrderBar ? 1 : 0);

  return (
    // pb-20 leaves room for the fixed bottom nav on phones (more for each bar stacked above it);
    // md:pb-0 removes it on desktop.
    <div className={`flex min-h-dvh flex-col md:pb-0 ${["pb-20", "pb-36", "pb-52"][phoneBars]}`}>
      <TopNav demoClock={health?.demo_clock} />
      {showOrderBar && <LiveOrderBar aboveCartBar={showCartBar} />}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-4 md:py-6">
        <Outlet context={{ health, healthError, reloadHealth: loadHealth }} />
      </main>
      <Footer dataMode={health?.data_mode} />
      {showCartBar && <ViewCartBar />}
      <BottomNav />
      {/* One of each sheet for the whole app; pages open them through their context */}
      <LocationPicker />
      <NeedByPicker />
      <SwitchCartDialog />
    </div>
  );
}
