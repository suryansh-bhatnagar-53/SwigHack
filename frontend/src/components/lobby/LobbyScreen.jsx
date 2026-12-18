// The squad lobby (Phase 6.7): a squad that hasn't picked a restaurant yet.
// Everyone fills in their preferences; the host taps "Plan our order" and picks one of the
// suggested carts. Updates by itself every 2.5 s (CartContext polls), like every cart screen.
//
// Phones: one column. lg (1024px+): the squad on the left, the plan on the right.
import { useEffect, useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import InviteCard from "../cart/InviteCard.jsx";
import SquadDeadline from "../cart/SquadDeadline.jsx";
import Avatar from "../ui/Avatar.jsx";
import PlanOptionCard from "./PlanOptionCard.jsx";
import PrefsForm from "./PrefsForm.jsx";

export default function LobbyScreen({ cart }) {
  return (
    <div className="mx-auto max-w-2xl space-y-3 lg:grid lg:max-w-5xl lg:grid-cols-2 lg:items-start lg:gap-4 lg:space-y-0">
      <div className="space-y-3">
        <DeliveringTo cart={cart} />
        <InviteCard cart={cart} />
        <SquadDeadline cart={cart} />
        <PrefsForm saved={cart.lobby.my_prefs} />
        <ReadyList cart={cart} />
      </div>
      <div className="space-y-3">
        <PlanPanel cart={cart} />
        <LobbyActions cart={cart} />
      </div>
    </div>
  );
}

/** Everyone's food goes to the host's spot: say so, so nobody waits at the wrong hostel. */
function DeliveringTo({ cart }) {
  return (
    <div className="flex gap-3 rounded-2xl bg-brand-50 px-4 py-3 ring-1 ring-brand-100">
      <span className="text-2xl" aria-hidden="true">
        📍
      </span>
      <div className="min-w-0">
        <p className="font-bold text-stone-800">Delivering to {cart.delivery_label}</p>
        <p className="text-xs text-stone-600">
          {cart.me.is_host ? "Your delivery spot" : `${cart.host_name}'s delivery spot (the host's)`}, for the whole squad.
          Restaurants and delivery times are checked for this spot.
        </p>
      </div>
    </div>
  );
}

function ReadyList({ cart }) {
  const owner = cart.group_deadline;
  const mine = cart.lobby.my_prefs;
  return (
    <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200">
      <h2 className="border-b border-stone-100 py-3 font-bold">
        Who's ready{" "}
        <span className="font-medium text-stone-400">
          ({cart.lobby.ready_count}/{cart.members.length})
        </span>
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
                {/* My own preferences, on my own line only: budgets stay private */}
                {m.is_me && mine && (
                  <p className="truncate text-xs text-stone-500">
                    ₹{mine.budget} · {mine.diet === "veg" ? "veg only" : "non-veg too"}
                    {mine.cravings && ` · "${mine.cravings}"`}
                  </p>
                )}
              </div>
              {m.prefs_ready ? (
                <span className="shrink-0 rounded-full bg-green-50 px-2.5 py-1 text-xs font-bold text-green-800 ring-1 ring-green-200">
                  ✓ ready
                </span>
              ) : (
                <span className="shrink-0 text-xs text-stone-400">filling in…</span>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

// What "Plan our order" does, in order. Planning is ONE request, so the browser can't know
// exactly where the server is: it moves on every few seconds and waits on the last stage.
// That's why earlier stages are only dimmed, never ticked ✓.
const STAGES = ["Reading cravings…", "Finding restaurants…", "Checking budgets…"];
const STAGE_MS = 2500;

function PlanningStages() {
  const [stage, setStage] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setStage((s) => Math.min(s + 1, STAGES.length - 1)), STAGE_MS);
    return () => clearInterval(timer);
  }, []);
  return (
    <ol className="mt-3 flex flex-col items-center gap-1 text-sm" role="status" aria-live="polite">
      {STAGES.map((text, i) => (
        <li
          key={text}
          className={i === stage ? "font-semibold text-brand-700" : i < stage ? "text-stone-400" : "text-stone-300"}
        >
          {i === stage && (
            <span className="mr-1 inline-block animate-pulse" aria-hidden="true">
              ⏳
            </span>
          )}
          {text}
        </li>
      ))}
    </ol>
  );
}

function PlanPanel({ cart }) {
  const { planOrder } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lobby = cart.lobby;
  const plan = lobby.plan;
  const isHost = cart.me.is_host;

  async function run() {
    setBusy(true);
    setError("");
    try {
      await planOrder();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const label = `${plan ? "↻ Plan again" : "✨ Plan our order"}${lobby.ai_available ? "" : " (without AI)"}`;
  const help = lobby.ai_available
    ? "The AI suggests up to 3 carts. The app checks every dish, veg rule, budget and the deadline before showing them."
    : "No AI key is set, so SquadSync picks dishes by simple rules: a dish you're craving, or the cheapest proper dish.";

  return (
    <section className="space-y-3">
      <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        {isHost ? (
          <>
            <button
              onClick={run}
              disabled={busy || !lobby.can_plan}
              className="w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy ? "Planning…" : label}
            </button>
            <p className="mt-2 text-center text-xs text-stone-500">{lobby.plan_blocked_reason ?? help}</p>
          </>
        ) : (
          <p className="text-sm text-stone-600">
            {plan
              ? `${cart.host_name} is choosing one of these. You can still change your preferences until then.`
              : `⏳ Waiting for ${cart.host_name} to plan the order. Fill in your preferences so you're included.`}
          </p>
        )}
        {busy && <PlanningStages />}
        {error && (
          <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </p>
        )}
      </div>

      {plan && (
        <>
          {plan.note && (
            <p className="rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-800" role="status">
              ℹ️ {plan.note}
            </p>
          )}
          {plan.message && (
            <p className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900" role="status">
              {plan.message}
            </p>
          )}
          {plan.options.map((option, index) => (
            <PlanOptionCard
              key={`${option.restaurant.id}-${index}`}
              option={option}
              index={index}
              plannedBy={plan.planned_by}
              isHost={isHost}
              hostName={cart.host_name}
            />
          ))}
        </>
      )}
    </section>
  );
}

/** Host: cancel the squad. Member: leave it. (The server checks the same rules.) */
function LobbyActions({ cart }) {
  const { leave, cancel } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const me = cart.me;

  async function run(action, question) {
    if (!window.confirm(question)) return;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  const link = "w-full py-1 text-sm font-semibold hover:underline disabled:opacity-50";
  return (
    <div>
      {me.is_host && me.can_cancel && (
        <button onClick={() => run(cancel, "Cancel this squad for everyone?")} disabled={busy} className={`${link} text-red-700`}>
          Cancel squad
        </button>
      )}
      {!me.is_host && me.can_leave && (
        <button onClick={() => run(leave, `Leave ${cart.host_name}'s squad?`)} disabled={busy} className={`${link} text-stone-600`}>
          Leave squad
        </button>
      )}
      {error && (
        <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
