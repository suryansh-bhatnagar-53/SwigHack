// The squad lobby (Phase 6.7): a squad that hasn't picked a restaurant yet.
// Everyone fills in their preferences; anyone can ask for a plan, and the host picks one of the
// suggested carts. Updates by itself every 2.5 s (CartContext polls), like every cart screen.
//
// Phones: one column. lg (1024px+): the squad on the left, the plan on the right.
// xl (1280px+): one column again, with the squad chat beside it (components/chat/ChatDock.jsx).
import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { ChatButton, ChatSide } from "../chat/ChatDock.jsx";
import InviteCard from "../cart/InviteCard.jsx";
import SquadDeliverySpot from "../cart/SquadDeliverySpot.jsx";
import SquadDeadline from "../cart/SquadDeadline.jsx";
import Avatar from "../ui/Avatar.jsx";
import PlanOptionCard from "./PlanOptionCard.jsx";
import PrefsForm from "./PrefsForm.jsx";
import { SearchIcon, SparkIcon } from "../ui/Icons.jsx";

export default function LobbyScreen({ cart }) {
  // "Plan with AI" is one request; the choice card starts it and the plan panel shows its stages.
  const { planOrder } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function runPlan() {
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

  return (
    <ChatSide code={cart.code}>
      <div className="mx-auto max-w-2xl space-y-3 lg:grid lg:max-w-5xl lg:grid-cols-2 lg:items-start lg:gap-4 lg:space-y-0 xl:max-w-2xl xl:grid-cols-1 xl:gap-3">
        <div className="space-y-3">
          <ChatButton code={cart.code} />
          <SquadDeliverySpot cart={cart} />
          <InviteCard cart={cart} />
          <SquadDeadline cart={cart} />
          <PrefsForm saved={cart.lobby.my_prefs} />
          <ChooseHow cart={cart} busy={busy} onPlan={runPlan} />
          <ReadyList cart={cart} />
        </div>
        <div className="space-y-3">
          <PlanPanel cart={cart} busy={busy} error={error} />
          <LobbyActions cart={cart} />
        </div>
      </div>
    </ChatSide>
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

/** Right under "Your preferences": the two ways to pick food, side by side (asked 18 Dec).
 *  ✨ AI: the app finds the best-suited dishes for each person (budget, veg, craving, deadline).
 *  Browse: the normal home/menu pages; the host picks the restaurant, everyone adds their own dishes. */
function ChooseHow({ cart, busy, onPlan }) {
  const navigate = useNavigate();
  const lobby = cart.lobby;
  const isHost = cart.me.is_host;

  function browse() {
    navigate("/");
    window.scrollTo(0, 0); // the "Picking food yourselves" banner is at the top
  }

  const aiTitle = lobby.plan ? "Plan again" : "Let AI pick for each of us";
  const aiHelp = lobby.ai_available
    ? "Finds the best dishes for every person: their budget, veg or not, craving and the deadline. Every option is checked by the app."
    : "No AI key is set, so simple rules pick: a dish each person craves, else the cheapest proper dish.";

  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <h2 className="font-bold">How do we pick the food?</h2>
      <p className="text-xs text-stone-500">
        {isHost
          ? "Choose one. You can switch until you lock the cart."
          : `Anyone can ask the AI for options; ${cart.host_name} (host) picks the one you order.`}
      </p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <button
          onClick={onPlan}
          disabled={busy || !lobby.can_plan}
          className="flex flex-col items-start gap-1 rounded-xl border-2 border-brand-500 bg-brand-50 p-3 text-left hover:bg-brand-100 disabled:cursor-not-allowed disabled:border-stone-200 disabled:bg-stone-50"
        >
          <span className="flex items-center gap-1.5 font-semibold text-brand-700">
            <SparkIcon className="h-4 w-4" /> {busy ? "Planning…" : aiTitle}
            {!lobby.ai_available && <span className="font-normal text-stone-500"> (without AI)</span>}
          </span>
          <span className="text-xs text-stone-600">{aiHelp}</span>
        </button>
        <button
          onClick={browse}
          className="flex flex-col items-start gap-1 rounded-xl border-2 border-stone-200 p-3 text-left hover:border-stone-400"
        >
          <span className="flex items-center gap-1.5 font-semibold">
            <SearchIcon className="h-4 w-4" /> {isHost ? "Browse & pick ourselves" : "Browse restaurants"}
          </span>
          <span className="text-xs text-stone-600">
            {isHost
              ? "Pick a restaurant from the menus; everyone adds their own dishes. Anyone over budget is warned privately."
              : `Look around. Once ${cart.host_name} picks a restaurant, you add your own dishes.`}
          </span>
        </button>
      </div>
      {lobby.plan_blocked_reason && (
        <p className="mt-2 text-xs text-stone-500">AI plan: {lobby.plan_blocked_reason}</p>
      )}
    </section>
  );
}

function PlanPanel({ cart, busy, error }) {
  const lobby = cart.lobby;
  const plan = lobby.plan;
  const isHost = cart.me.is_host;
  const showBox = busy || error || !isHost;

  return (
    <section className="space-y-3">
      {showBox && (
      <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        {!isHost && (
          <p className="text-sm text-stone-600">
            {plan?.options.length > 0
              ? `${cart.host_name} picks one of these. You can still change your preferences until then.`
              : `Fill in your preferences so you're included, then ask the AI, or wait for ${cart.host_name}.`}
          </p>
        )}
        {busy && <PlanningStages />}
        {error && (
          <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </p>
        )}
      </div>
      )}

      {plan && (
        <>
          {plan.asked_by && (
            <p className="flex items-center gap-1.5 text-xs font-semibold text-brand-700">
              <SparkIcon className="h-3.5 w-3.5" /> Asked by {plan.asked_by}
            </p>
          )}
          {plan.note && (
            <p className="rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-800" role="status">
              ℹ️ {plan.note}
            </p>
          )}
          {plan.dropped?.length > 0 && plan.options.length > 0 && (
            <p className="rounded-xl bg-stone-100 px-3 py-2 text-xs text-stone-600" role="status">
              Removed after a change: {plan.dropped.join("; ")}.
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
