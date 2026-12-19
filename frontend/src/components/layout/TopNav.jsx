// Top bar on every page: "Delivering to <place> ▾" (opens the location picker; in a squad it shows the
// squad's spot instead, marked "Squad", and opens the squad screen), the VEG switch,
// the deadline picker ("Gate 9:00 PM ▾" with a clock icon), and the demo-time chip. Phones also get the logo and a Log in
// button here, because the sidebar (with the nav and the account link) is hidden below 768px.
// Below 640px (sm) the delivery spot gets its own second line, so its full name always shows (it may wrap).
// The bar's height therefore changes; --topbar-h (set below) tells sticky things where the bar ends.
import { useEffect, useRef } from "react";
import { Link, useNavigate } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import { squadSpotPage, useDeliveryTarget } from "../../context/CartContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { describeNeedBy, useNeedBy } from "../../context/NeedByContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import { Chevron, ClockIcon, SquadIcon } from "../ui/Icons.jsx";
import Logo from "../ui/Logo.jsx";
import NotificationBell from "./NotificationBell.jsx";
import VegToggle from "./VegToggle.jsx";

export default function TopNav({ demoClock }) {
  const { campus, openPicker } = useDeliveryLocation();
  // In a squad this is the squad's spot (the host sets it on the squad/cart screen), else my own location.
  const { location, squad } = useDeliveryTarget();
  const { needBy, openNeedByPicker } = useNeedBy();
  const { user } = useAuth();
  const navigate = useNavigate();
  const changeSpot = () => (squad ? navigate(squadSpotPage(squad)) : openPicker());

  // The bar's real height in px as the CSS variable --topbar-h, for things that stick right under it
  // (the menu's section tabs, the bell's list on phones). It changes with the window and the spot's name.
  const bar = useRef(null);
  useEffect(() => {
    const element = bar.current;
    const update = () => document.documentElement.style.setProperty("--topbar-h", `${element.offsetHeight}px`);
    update(); // right away, then on every size change
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return (
    <header ref={bar} className="sticky top-0 z-20 bg-white shadow-[0_8px_24px_-16px_rgba(0,0,0,0.25)]">
      {/* Phones: two lines (logo + buttons, then the spot), so this wraps. sm+: one line of fixed height. */}
      <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-3 gap-y-2 px-4 pt-3 pb-2.5 sm:h-16 sm:flex-nowrap sm:py-0 md:h-20 md:px-8">
        <Link to="/" className="md:hidden" aria-label="SquadSync home">
          <Logo compact size={34} />
        </Link>

        {/* My location: opens the location picker (components/discovery/LocationPicker.jsx).
            In a squad: the squad's spot; opens the squad screen, where the host can change it.
            Phones: last, on a line of its own (order-last + full width). */}
        <button
          onClick={changeSpot}
          className="group order-last flex w-full min-w-0 items-center gap-2 text-left sm:order-none sm:w-auto sm:flex-1 md:flex-initial"
          title={squad ? "Your squad's delivery spot (the host can change it)" : "Change delivery location"}
        >
          <span className="hidden shrink-0 border-b-2 border-stone-900 font-bold group-hover:border-brand-500 group-hover:text-brand-600 sm:inline md:hidden lg:inline">
            Delivering to
          </span>
          {squad && (
            // Below lg (1024px) the bar is tight: just the squad icon, so the spot's name still fits next to it.
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-brand-50 p-1 text-xs font-bold text-brand-700 lg:px-2 lg:py-0.5">
              <SquadIcon className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only lg:not-sr-only">Squad</span>
            </span>
          )}
          {/* Phones: the whole name, wrapping if it is long. sm+: one line, cut with "…" if needed. */}
          <span className="min-w-0 break-words font-semibold text-stone-800 sm:truncate sm:font-normal sm:text-stone-500 md:max-w-[320px]">
            {location?.label ?? "Choose spot"}
          </span>
          <Chevron className="h-5 w-5 shrink-0 text-brand-500" />
        </button>

        <div className="hidden md:block">
          <VegToggle />
        </div>

        <div className="ml-auto flex shrink-0 items-center gap-2">
          <div className="md:hidden">
            <VegToggle />
          </div>
          {/* Opens the deadline picker (components/discovery/NeedByPicker.jsx) */}
          <button
            onClick={openNeedByPicker}
            className={`flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs font-semibold md:text-sm ${
              needBy.kind === "none"
                ? "border-dashed border-brand-200 text-brand-600 hover:border-brand-500"
                : "border-brand-200 bg-brand-50 text-brand-700 hover:border-brand-500"
            }`}
            title="Need it by a certain time?"
          >
            <ClockIcon className="h-4 w-4 shrink-0" />
            <span className="hidden max-w-[120px] truncate sm:inline lg:max-w-[180px]">
              {needBy.kind === "none" ? "Need it by…" : describeNeedBy(needBy, campus)}
            </span>
            <Chevron className="h-4 w-4 shrink-0" />
          </button>

          {demoClock && (
            <span
              className="hidden items-center gap-1 rounded-full bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-800 lg:flex md:text-sm"
              title="DEMO_CLOCK is set in backend/.env: the app is pretending it is a different time"
            >
              <ClockIcon className="h-4 w-4" /> Demo time
            </span>
          )}

          {user && <NotificationBell />}

          {user ? (
            <Link to="/login" className="md:hidden" title={`Logged in as ${user.name}`}>
              <Avatar name={user.name} className="h-8 w-8 text-sm" />
            </Link>
          ) : (
            <Link to="/login" className="rounded-full bg-brand-500 px-3 py-1.5 text-xs font-bold text-white md:hidden">
              Log in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
