// The squad's invite code + link (copy buttons). Used by the squad page and the squad lobby.
// Nobody new can join once the cart is locked, so then it only says so.
import { useState } from "react";

export default function InviteCard({ cart }) {
  const [copied, setCopied] = useState("");
  const link = `${window.location.origin}/join/${cart.code}`;
  const r = cart.restaurant; // null in a squad lobby (no restaurant yet)

  async function copy(text, what) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
    } catch {
      setCopied("Copy failed: select the text instead");
    }
  }

  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <p className="text-sm text-stone-500">
        {r ? `${r.emoji} ${r.name}` : "✨ Planning together"} · {cart.host_name}'s squad · to {cart.delivery_label}
      </p>
      {cart.status !== "locked" ? (
        <>
          <p className="mt-3 text-xs font-bold uppercase tracking-wide text-stone-500">Invite code</p>
          <p className="font-mono text-4xl font-extrabold tracking-[0.25em] text-brand-600 select-all">{cart.code}</p>
          <p className="mt-1 break-all text-xs text-stone-500 select-all">{link}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              onClick={() => copy(cart.code, "Code copied")}
              className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
            >
              Copy code
            </button>
            <button
              onClick={() => copy(link, "Link copied")}
              className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50"
            >
              Copy invite link
            </button>
            {copied && (
              <span className="self-center text-sm font-semibold text-ok-500" role="status">
                ✓ {copied}
              </span>
            )}
          </div>
        </>
      ) : (
        <p className="mt-3 rounded-xl bg-stone-100 px-3 py-2 text-sm text-stone-700">
          🔒 The cart is locked, so nobody new can join (code {cart.code}).
        </p>
      )}
    </section>
  );
}
