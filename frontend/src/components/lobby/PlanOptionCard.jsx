// One suggested cart from "Plan our order": the restaurant, its 🟢🟠 badge against the squad
// deadline, why it fits, each person's dishes and EXACT share (the backend's bill maths, fees +
// GST included), "I want this" votes for everyone, and "Use this" for the host (one option =
// one restaurant, one bill). Only my own line shows my budget.
import { useState } from "react";
import { useNavigate } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { formatRupees } from "../../lib/format.js";
import DeadlineBadge from "../discovery/DeadlineBadge.jsx";
import RatingBadge from "../discovery/RatingBadge.jsx";
import Avatar from "../ui/Avatar.jsx";
import VegDot from "../ui/VegDot.jsx";

export default function PlanOptionCard({ option, index, plannedBy, isHost, hostName }) {
  const { choosePlan, votePlan } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const r = option.restaurant;

  async function chooseThis() {
    setBusy(true);
    setError("");
    try {
      await choosePlan(index);
      navigate("/cart"); // a normal squad cart now: members can still change their dishes
    } catch (err) {
      setError(err.message); // e.g. a dish sold out since: "Plan the order again."
      setBusy(false);
    }
  }

  async function toggleVote() {
    setError("");
    try {
      await votePlan(option.my_vote ? null : index);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <article
      className={`rounded-2xl bg-white p-4 shadow-sm ring-1 ${option.most_wanted ? "ring-2 ring-brand-500" : "ring-stone-200"}`}
    >
      <div className="flex items-start gap-3">
        <div className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-brand-50 text-2xl" aria-hidden="true">
          {r.emoji}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-bold uppercase tracking-wide text-stone-500">
            Option {index + 1}{" "}
            <span
              className={`ml-1 rounded-full px-2 py-0.5 normal-case tracking-normal ${
                plannedBy === "ai" ? "bg-brand-50 text-brand-700" : "bg-stone-100 text-stone-600"
              }`}
            >
              {plannedBy === "ai" ? "✨ AI suggestion" : "Without AI"}
            </span>
            {option.most_wanted && (
              <span className="ml-1 rounded-full bg-brand-500 px-2 py-0.5 normal-case tracking-normal text-white">Most wanted</span>
            )}
          </p>
          <h3 className="truncate text-lg font-extrabold">{r.name}</h3>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-stone-500">
            <RatingBadge rating={r.rating} />
            <span>{r.eta_label}</span>
            <span>· {r.cuisines.slice(0, 2).join(", ")}</span>
          </p>
          <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1.5" />
        </div>
      </div>

      <p className="mt-3 rounded-xl bg-brand-50/60 px-3 py-2 text-sm text-stone-700">{option.why}</p>
      {option.updated_note && (
        <p className="mt-1.5 text-xs font-medium text-sky-800">{option.updated_note} (updated automatically, no AI)</p>
      )}

      <ul className="mt-2">
        {option.people.map((person) => (
          <li key={person.user_id} className="flex gap-3 border-b border-stone-100 py-2.5 last:border-0">
            <Avatar name={person.name} className="h-8 w-8 text-xs" />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold">
                {person.name}
                {person.is_me && <span className="font-medium text-stone-500"> (you)</span>}
              </p>
              {person.dishes.length === 0 ? (
                <p className="text-xs text-stone-400">No preferences given: nothing picked</p>
              ) : (
                person.dishes.map((dish) => (
                  <p key={dish.menu_item_id} className="flex items-start gap-1.5 text-sm text-stone-700">
                    <VegDot isVeg={dish.is_veg} className="mt-0.5" />
                    <span className="min-w-0">
                      {dish.name} × {dish.qty}
                    </span>
                  </p>
                ))
              )}
            </div>
            <div className="shrink-0 text-right">
              <p className="font-bold">{formatRupees(person.pays)}</p>
              {person.my_budget != null && (
                <p className="text-xs text-stone-500">of your {formatRupees(person.my_budget)}</p>
              )}
            </div>
          </li>
        ))}
      </ul>

      {/* Votes: who'd like this one. The host sees them before tapping "Use this". */}
      <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-stone-100 pt-3">
        <button
          onClick={toggleVote}
          aria-pressed={option.my_vote}
          className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${
            option.my_vote
              ? "border-brand-500 bg-brand-500 text-white hover:bg-brand-600"
              : "border-stone-300 text-stone-700 hover:border-brand-500 hover:text-brand-700"
          }`}
          title={option.my_vote ? "Tap to take your vote back" : "Tell the squad you'd like this option"}
        >
          {option.my_vote ? "✓ You want this" : "I want this"}
        </button>
        <span className="text-xs text-stone-500">
          {option.votes.length === 0
            ? "No votes yet"
            : `${option.votes.length} ${option.votes.length === 1 ? "wants" : "want"} this: ${option.votes.join(", ")}`}
        </span>
      </div>

      <div className="mt-2 flex items-center justify-between gap-3 border-t border-stone-100 pt-3">
        <p className="min-w-0 text-sm">
          <span className="font-bold">Total {formatRupees(option.total)}</span>
          <span className="block text-xs text-stone-500">fees + GST included · each share is exact</span>
        </p>
        {isHost ? (
          <button
            onClick={chooseThis}
            disabled={busy}
            className="shrink-0 whitespace-nowrap rounded-xl bg-brand-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy ? "Filling the cart…" : "Use this"}
          </button>
        ) : (
          <p className="shrink-0 text-right text-xs text-stone-500">{hostName} picks one for everyone</p>
        )}
      </div>
      {error && (
        <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </article>
  );
}
