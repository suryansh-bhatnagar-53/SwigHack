// Small print at the bottom of every page. Says plainly that nothing here is real.
import { Link } from "react-router";

export default function Footer({ dataMode }) {
  // Mock mode uses our own fictional restaurants, so we must not call it "Swiggy data".
  // (Each page's badge says what it actually shows: live mode falls back if Swiggy can't answer.)
  const dataLabel = {
    live: "Data: Swiggy (live, read-only)",
    replay: "Data: Swiggy, recorded earlier (replay)",
  }[dataMode] ?? "Data: fictional mock restaurants";
  return (
    <footer className="border-t border-stone-200 bg-white">
      <div className="mx-auto max-w-[1280px] px-4 py-4 text-center text-xs text-stone-500 md:px-8 md:text-left">
        <span className="font-semibold text-stone-600">SquadSync</span> · student prototype ·{" "}
        {dataLabel} · No real orders or payments · Not an official Swiggy product · Illustrative photos (mock
        restaurants only): Wikimedia Commons, see IMAGE_CREDITS.md ·{" "}
        <Link to="/status" className="underline hover:text-stone-700">
          Server status
        </Link>
      </div>
    </footer>
  );
}
