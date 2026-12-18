// The frame around every page. One layout, two looks:
//  - md+ (768px and up): a fixed left sidebar (collapsible "shutter", remembered in localStorage)
//    + the top bar; pages may add the squad/cart panel on the right from lg (1024px).
//  - phones (< 768px): top bar + fixed bottom nav (+ the "View cart" and "Order on the way" bars).
import { useCallback, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router";
import { apiGet } from "../../api/client.js";
import { useCart } from "../../context/CartContext.jsx";
import { NotificationsProvider } from "../../context/NotificationsContext.jsx";
import { SHOW_SMALL_PRINT } from "../../lib/smallPrint.js";
import SwitchCartDialog from "../cart/SwitchCartDialog.jsx";
import ViewCartBar from "../cart/ViewCartBar.jsx";
import LocationPicker from "../discovery/LocationPicker.jsx";
import NeedByPicker from "../discovery/NeedByPicker.jsx";
import LiveOrderBar from "../order/LiveOrderBar.jsx";
import BottomNav from "./BottomNav.jsx";
import Footer from "./Footer.jsx";
import Sidebar from "./Sidebar.jsx";
import TopNav from "./TopNav.jsx";

const COLLAPSE_KEY = "squadsync_nav_collapsed";

export default function AppLayout() {
  // Server status is fetched once here and shared: the top bar shows the demo clock,
  // the footer shows the data mode, and pages read it with useOutletContext().
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSE_KEY) === "1");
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

  function toggleSidebar() {
    localStorage.setItem(COLLAPSE_KEY, collapsed ? "0" : "1");
    setCollapsed(!collapsed);
  }

  // Phones: the "View cart" bar on the pages where you add dishes (not on the cart itself).
  const browsing = pathname === "/" || pathname.startsWith("/restaurant/") || pathname.startsWith("/category/");
  const showCartBar = browsing && cart?.item_count > 0;
  // Phase 6: "🛵 Order on the way" on every page, except that order's own tracking page.
  const showOrderBar = liveOrder != null && pathname !== `/orders/${liveOrder.id}`;
  const phoneBars = (showCartBar ? 1 : 0) + (showOrderBar ? 1 : 0);

  return (
    <NotificationsProvider>
    <div className="min-h-dvh">
      <Sidebar collapsed={collapsed} onToggle={toggleSidebar} />

      {/* The page moves right by the sidebar's width (md+). On phones, the bottom padding leaves room
          for the fixed bottom nav, and more for each bar stacked above it. */}
      <div
        className={`flex min-h-dvh flex-col transition-[padding] duration-200 md:pb-0 ${collapsed ? "md:pl-[76px]" : "md:pl-60"} ${
          ["pb-20", "pb-36", "pb-52"][phoneBars]
        }`}
      >
        <TopNav demoClock={health?.demo_clock} />
        {showOrderBar && <LiveOrderBar aboveCartBar={showCartBar} />}
        <main className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-4 md:px-8 md:py-6">
          <Outlet context={{ health, healthError, reloadHealth: loadHealth }} />
        </main>
        {SHOW_SMALL_PRINT && <Footer dataMode={health?.data_mode} />}
      </div>

      {showCartBar && <ViewCartBar />}
      <BottomNav />
      {/* One of each sheet for the whole app; pages open them through their context */}
      <LocationPicker />
      <NeedByPicker />
      <SwitchCartDialog />
    </div>
    </NotificationsProvider>
  );
}
