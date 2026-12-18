// Top bar on every page: "Delivering to <place> ▾" (opens the location picker), the VEG switch,
// the deadline picker ("Gate 9:00 PM ▾" with a clock icon), and the demo-time chip. Phones also get the logo and a Log in
// button here, because the sidebar (with the nav and the account link) is hidden below 768px.
import { Link } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { describeNeedBy, useNeedBy } from "../../context/NeedByContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import { Chevron, ClockIcon } from "../ui/Icons.jsx";
import Logo from "../ui/Logo.jsx";
import NotificationBell from "./NotificationBell.jsx";
import VegToggle from "./VegToggle.jsx";

export default function TopNav({ demoClock }) {
  const { location, campus, openPicker } = useDeliveryLocation();
  const { needBy, openNeedByPicker } = useNeedBy();
  const { user } = useAuth();

  return (
    <header className="sticky top-0 z-20 bg-white shadow-[0_8px_24px_-16px_rgba(0,0,0,0.25)]">
      <div className="mx-auto flex h-16 max-w-[1280px] items-center gap-3 px-4 md:h-20 md:px-8">
        <Link to="/" className="md:hidden" aria-label="SquadSync home">
          <Logo compact size={34} />
        </Link>

        {/* Opens the location picker (components/discovery/LocationPicker.jsx) */}
        <button onClick={openPicker} className="group flex min-w-0 flex-1 items-center gap-2 text-left md:flex-initial" title="Change delivery location">
          <span className="hidden shrink-0 border-b-2 border-stone-900 font-bold group-hover:border-brand-500 group-hover:text-brand-600 sm:inline md:hidden lg:inline">
            Delivering to
          </span>
          <span className="truncate font-semibold text-stone-800 sm:font-normal sm:text-stone-500 md:max-w-[320px]">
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
