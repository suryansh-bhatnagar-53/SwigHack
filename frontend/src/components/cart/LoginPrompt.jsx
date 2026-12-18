// "Log in first" box for pages that need a user. Comes back to this page after logging in.
import { Link, useLocation } from "react-router";

export default function LoginPrompt({ emoji = "🔑", text }) {
  const { pathname } = useLocation();
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        {emoji}
      </div>
      <p className="mt-3 text-stone-600">{text}</p>
      <Link
        to={`/login?next=${encodeURIComponent(pathname)}`}
        className="mt-4 inline-block rounded-xl bg-brand-500 px-5 py-2.5 font-semibold text-white hover:bg-brand-600"
      >
        Log in
      </Link>
    </div>
  );
}
