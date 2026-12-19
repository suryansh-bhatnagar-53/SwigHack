// Apka AI, after "Make the squad": the squad's code and a message ready to paste into WhatsApp (or
// any chat), in the chat's language, plus the phone's share sheet. The app sends nothing itself:
// the user copies or shares. The spot and the deadline's label come from the server's cart view.
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { NEXT_STEP, SQUAD_MADE, inviteMessage } from "../../lib/apkaTexts.js";

export default function SquadInvite({ squad, lang }) {
  const [copied, setCopied] = useState(null); // null | "ok" | "failed"
  const card = useRef(null);

  // Making the squad re-renders the page (the top bar gets the squad chip) and phones end up at the
  // top: bring the invite into view once, so the code and the message are the first thing seen.
  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    card.current?.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
  }, []);
  const link = `${window.location.origin}/join/${squad.code}`;
  const message = inviteMessage(lang, { code: squad.code, link, spot: squad.spot, due: squad.due });
  const canShare = typeof navigator.share === "function"; // phones (and some desktops)

  async function copy() {
    try {
      await navigator.clipboard.writeText(message);
      setCopied("ok");
    } catch {
      setCopied("failed");
    }
  }

  async function share() {
    try {
      await navigator.share({ text: message });
    } catch {
      // the share sheet was closed: nothing to do
    }
  }

  return (
    <section ref={card} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200" aria-live="polite">
      <h2 className="font-bold">{SQUAD_MADE[lang]}</h2>
      <p className="mt-1 text-sm text-stone-600">{NEXT_STEP[lang]}</p>

      <p className="mt-3 text-xs font-bold uppercase tracking-wide text-stone-500">Invite code</p>
      <p className="font-mono text-3xl font-extrabold tracking-[0.25em] text-brand-600 select-all">{squad.code}</p>
      <p className="mt-0.5 break-all text-xs text-stone-500 select-all">{link}</p>

      <p className="mt-3 text-xs font-bold uppercase tracking-wide text-stone-500">Message for your friends</p>
      <p className="mt-1 whitespace-pre-wrap break-words rounded-xl bg-stone-50 p-3 text-sm text-stone-800 ring-1 ring-stone-200 select-all">
        {message}
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          onClick={copy}
          className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
        >
          Copy message
        </button>
        {canShare && (
          <button
            onClick={share}
            className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50"
          >
            Share…
          </button>
        )}
        <Link
          to="/squad"
          className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50"
        >
          Open the Squad page
        </Link>
        {copied && (
          <span className={`text-sm font-semibold ${copied === "ok" ? "text-ok-500" : "text-red-700"}`} role="status">
            {copied === "ok" ? "✓ Message copied" : "Copy failed: select the text instead"}
          </span>
        )}
      </div>
    </section>
  );
}
