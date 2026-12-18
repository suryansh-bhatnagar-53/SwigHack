// The squad screen: invite code + link, who's in, each person's deadline, and the squad
// deadline (the earliest one, and whose it is). Without a cart: join one with a code.
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import SquadDeadline from "../components/cart/SquadDeadline.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart } from "../context/CartContext.jsx";
import { formatRupees } from "../lib/format.js";

export default function SquadPage() {
  const { user, checking } = useAuth();
  const { cart, loaded } = useCart();

  if (checking) return <SkeletonCards count={2} />;
  if (!user) return <LoginPrompt emoji="👥" text="Log in to start or join a squad." />;
  if (!loaded) return <SkeletonCards count={2} />;

  if (!cart) {
    return (
      <div className="mx-auto max-w-md space-y-3">
        <JoinByCode title="Join your squad" />
        <div className="rounded-2xl bg-white p-4 text-sm text-stone-600 shadow-sm ring-1 ring-stone-200">
          <p className="font-bold text-stone-800">Or start one</p>
          <p className="mt-1">
            Open a restaurant and tap <strong>👥 Start Group Order</strong>. You'll get a code to send your friends.
          </p>
          <Link to="/" className="mt-3 inline-block font-semibold text-brand-600 hover:underline">
            Browse restaurants →
          </Link>
        </div>
      </div>
    );
  }

  const owner = cart.group_deadline;

  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <InviteCard cart={cart} />
      <SquadDeadline cart={cart} />

      <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200">
        <h2 className="border-b border-stone-100 py-3 font-bold">
          In the squad <span className="font-medium text-stone-400">({cart.members.length})</span>
        </h2>
        <ul>
          {cart.members.map((m) => {
            const isEarliest = owner?.user_id === m.user_id && cart.members.length > 1;
            return (
              <li key={m.user_id} className="flex items-center gap-3 border-b border-stone-100 py-3 last:border-0">
                <Avatar name={m.name} />
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">
                    {m.name}
                    {m.is_me && <span className="font-medium text-stone-500"> (you)</span>}
                    {m.is_host && (
                      <span className="ml-2 rounded-full bg-brand-50 px-2 py-0.5 text-xs font-bold text-brand-700">Host</span>
                    )}
                  </p>
                  <p className={`truncate text-xs ${isEarliest ? "font-semibold text-brand-700" : "text-stone-500"}`}>
                    {m.deadline ? `${m.deadline.label} · ${m.deadline.due_label}` : "No deadline"}
                    {isEarliest && " · ⏰ earliest"}
                  </p>
                </div>
                <p className="shrink-0 text-right text-xs text-stone-500">
                  {m.item_count} {m.item_count === 1 ? "item" : "items"}
                  <br />
                  <span className="text-sm font-semibold text-stone-800">{formatRupees(m.added_total)}</span>
                </p>
              </li>
            );
          })}
        </ul>
      </section>

      <Link
        to="/cart"
        className="block rounded-xl bg-brand-500 py-3 text-center font-semibold text-white hover:bg-brand-600"
      >
        Open cart · {cart.item_count} {cart.item_count === 1 ? "item" : "items"} · {formatRupees(cart.item_total)}
      </Link>

      <JoinByCode title="Have a different code?" small />
    </div>
  );
}

function InviteCard({ cart }) {
  const [copied, setCopied] = useState("");
  const link = `${window.location.origin}/join/${cart.code}`;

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
        {cart.restaurant.emoji} {cart.restaurant.name} · {cart.host_name}'s squad · to {cart.delivery_label}
      </p>
      {cart.status === "open" ? (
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

function JoinByCode({ title, small = false }) {
  const [code, setCode] = useState("");
  const navigate = useNavigate();

  function submit(event) {
    event.preventDefault();
    navigate(`/join/${code}`);
  }

  return (
    <form onSubmit={submit} className={`rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200 ${small ? "text-sm" : ""}`}>
      <label htmlFor={`code-${title}`} className="font-bold text-stone-800">
        {title}
      </label>
      {!small && <p className="text-sm text-stone-500">Type the 6-character code your friend sent you.</p>}
      <div className="mt-2 flex gap-2">
        <input
          id={`code-${title}`}
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
          maxLength={6}
          placeholder="K7QX2M"
          autoComplete="off"
          className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2 font-mono text-lg tracking-widest uppercase focus:border-brand-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={code.length !== 6}
          className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          Join
        </button>
      </div>
    </form>
  );
}
