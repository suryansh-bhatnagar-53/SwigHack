// Apka AI (C3): chat with an assistant that finds out what you want, then offers carts within your
// budget. Flow:
//   1. Chat: each message goes to POST /api/assistant/chat with the chat so far and the "brief"
//      (who, food, mood, veg, budget, time). The backend answers with the AI, or with simple rules
//      without an AI key, and cleans every field. Quick-reply chips help on phones.
//   2. Brief complete, "just me": POST /api/assistant/carts -> 1-3 carts the app has checked
//      (dishes, veg, exact total vs budget, deadline). "Show other carts" asks again without the
//      places already shown (max 3 times).
//   3. "Use this cart" -> POST /api/assistant/use (checked again) -> a normal solo cart -> /cart.
//      Nothing is ordered here: locking, the bill and the confirm screen work as always.
//   A squad brief -> "Make the squad" (the tap is the confirmation): the normal lobby
//   (POST /api/carts/lobby with the chat's time) + my preferences from the brief. The chat then
//   stays here and shows the code, the link and a message for friends (components/assistant/SquadInvite).
// The chat answers in the user's language ("en", "hinglish", "hi": the backend decides and sends it
// back; the page keeps it and sends it with the next message). Quick replies follow that language.
// The chat is kept in sessionStorage (this tab only) so it survives moving between pages.
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { apiPatch, apiPost } from "../api/client.js";
import SquadInvite from "../components/assistant/SquadInvite.jsx";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import DeadlineBadge from "../components/discovery/DeadlineBadge.jsx";
import RatingBadge from "../components/discovery/RatingBadge.jsx";
import { SendIcon, SparkIcon } from "../components/ui/Icons.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { CHIPS, textsFor } from "../lib/apkaTexts.js";
import { formatHhmm, formatRupees } from "../lib/format.js";

const STORE_KEY = "squadsync_apka_ai";
const MAX_REFRESHES = 3;
const EMPTY = {
  messages: [],
  brief: {},
  lang: null, // the chat's language so far (null = not known yet)
  carts: null,
  shown: [],
  refreshes: 0,
  note: null,
  byAi: null,
  squad: null, // after "Make the squad": {code, spot, due} for the invite
};

function missing(brief) {
  if (!brief.who) return "who";
  if (!brief.food && !brief.mood) return "food";
  if (brief.veg === null || brief.veg === undefined) return "veg";
  if (!brief.budget) return "budget";
  if (!brief.by && !brief.no_deadline) return "time";
  return null;
}

function readStore() {
  try {
    return { ...EMPTY, ...JSON.parse(sessionStorage.getItem(STORE_KEY)) };
  } catch {
    return EMPTY;
  }
}

export default function ApkaAiPage() {
  const { user } = useAuth();
  if (!user) return <LoginPrompt emoji="✨" text="Log in to chat with Apka AI." />;
  return <Chat />;
}

function Chat() {
  const [state, setState] = useState(readStore);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const { location } = useDeliveryLocation();
  const endRef = useRef(null);

  useEffect(() => {
    sessionStorage.setItem(STORE_KEY, JSON.stringify(state));
    // Once the squad is made, the invite card scrolls itself into view instead (SquadInvite).
    if (!state.squad) endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [state]);

  // First visit: the assistant asks the first question.
  useEffect(() => {
    if (state.messages.length === 0) send("", true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function send(message, opening = false) {
    const words = message.trim();
    if (!opening && !words) return;
    const messages = opening ? [] : [...state.messages, { role: "user", text: words }];
    setState((s) => ({ ...s, messages }));
    setText("");
    setBusy("chat");
    setError("");
    try {
      const answer = await apiPost("/api/assistant/chat", { messages, brief: state.brief, lang: state.lang });
      const next = {
        ...state,
        messages: [...messages, { role: "assistant", text: answer.reply }],
        brief: answer.brief,
        lang: opening ? state.lang : answer.lang,
        note: answer.note,
        byAi: answer.by_ai,
      };
      setState(next);
      if (answer.ready && answer.brief.who === "me") await findCarts(next, []);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function findCarts(current, exclude) {
    if (!location) return;
    setBusy("carts");
    setError("");
    try {
      const carts = await apiPost("/api/assistant/carts", {
        brief: current.brief,
        delivery_lat: location.lat,
        delivery_lng: location.lng,
        exclude,
      });
      const ids = carts.options.map((o) => o.restaurant.id);
      setState({ ...current, carts, shown: [...exclude, ...ids], refreshes: current.refreshes + (exclude.length ? 1 : 0) });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  function startOver() {
    sessionStorage.removeItem(STORE_KEY);
    setState(EMPTY);
    setTimeout(() => send("", true), 0);
  }

  const asking = missing(state.brief);
  const ready = asking === null;
  const lang = textsFor(state.lang);
  const chips = CHIPS[lang][asking];

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-3">
      <header className="flex items-center gap-3">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-brand-500 text-white">
          <SparkIcon className="h-6 w-6" />
        </span>
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-extrabold">Apka AI</h1>
          <p className="text-xs text-stone-500">
            Tell me what you feel like eating. I find carts within your budget and time; you always confirm the order.
          </p>
        </div>
        <button onClick={startOver} className="shrink-0 text-sm font-semibold text-brand-600 hover:underline">
          Start over
        </button>
      </header>

      <BriefCard brief={state.brief} />

      <section className="space-y-2 rounded-2xl bg-white p-3 shadow-sm ring-1 ring-stone-200" aria-live="polite">
        {state.messages.map((m, i) => (
          <Bubble key={i} message={m} />
        ))}
        {busy === "chat" && <Bubble message={{ role: "assistant", text: "…" }} />}
        {state.note && <p className="px-1 text-xs text-stone-500">Without AI: {state.note}</p>}
        <div ref={endRef} />
      </section>

      {!ready && chips && (
        <div className="flex flex-wrap gap-2">
          {chips.map((chip) => (
            <button
              key={chip}
              onClick={() => send(chip)}
              disabled={Boolean(busy)}
              className="rounded-full border border-brand-200 bg-white px-3 py-1.5 text-sm font-medium text-brand-700 hover:border-brand-500 disabled:opacity-50"
            >
              {chip}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="flex gap-2"
      >
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={300}
          placeholder={ready ? "Change anything: “make it veg”, “₹300 instead”…" : "Type your answer…"}
          className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2.5 focus:border-brand-500 focus:outline-none"
          aria-label="Message to Apka AI"
        />
        <button
          type="submit"
          disabled={Boolean(busy) || !text.trim()}
          className="grid w-12 shrink-0 place-items-center rounded-xl bg-brand-500 text-white hover:bg-brand-600 disabled:opacity-50"
          aria-label="Send"
        >
          <SendIcon className="h-5 w-5" />
        </button>
      </form>

      {error && (
        <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}

      {state.squad && <SquadInvite squad={state.squad} lang={lang} />}
      {ready && state.brief.who === "squad" && !state.squad && (
        <MakeSquad brief={state.brief} onMade={(squad) => setState((s) => ({ ...s, squad }))} />
      )}
      {ready && state.brief.who === "me" && (
        <Carts
          state={state}
          busy={busy === "carts"}
          onFind={() => findCarts(state, [])}
          onMore={() => findCarts(state, state.shown)}
        />
      )}
    </div>
  );
}

function Bubble({ message }) {
  const mine = message.role === "user";
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <p
        className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 text-sm ${
          mine ? "rounded-br-md bg-brand-500 text-white" : "rounded-bl-md bg-stone-100 text-stone-800"
        }`}
      >
        {message.text}
      </p>
    </div>
  );
}

/** What Apka AI understood so far, as small chips. */
function BriefCard({ brief }) {
  const parts = [
    brief.who && (brief.who === "me" ? "Just me" : "Squad"),
    brief.food,
    brief.mood,
    brief.veg === true ? "Veg" : brief.veg === false ? "Non-veg" : null,
    brief.budget && `Budget ${formatRupees(brief.budget)}`,
    brief.by ? `By ${formatHhmm(brief.by)}` : brief.no_deadline ? "No rush" : null,
  ].filter(Boolean);
  if (parts.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs">
      <span className="font-semibold uppercase tracking-wide text-stone-500">Your brief</span>
      {parts.map((p) => (
        <span key={p} className="rounded-full bg-brand-50 px-2.5 py-1 font-medium text-brand-800 ring-1 ring-brand-100">
          {p}
        </span>
      ))}
    </div>
  );
}

function Carts({ state, busy, onFind, onMore }) {
  const carts = state.carts;
  if (!carts) {
    return (
      <button onClick={onFind} disabled={busy} className="rounded-xl bg-brand-500 py-3 font-semibold text-white disabled:opacity-50">
        {busy ? "Finding carts…" : "Find carts"}
      </button>
    );
  }
  const canMore = state.refreshes < MAX_REFRESHES;
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-bold">
          Carts for you{" "}
          <span className="text-sm font-medium text-stone-500">{carts.planned_by === "ai" ? "· AI picks" : "· without AI"}</span>
        </h2>
        {carts.deadline_label && <span className="text-xs text-stone-500">{carts.deadline_label}</span>}
      </div>
      {carts.note && <p className="rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-800">{carts.note}</p>}
      {carts.message && <p className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">{carts.message}</p>}
      {carts.options.map((option) => (
        <CartOption key={option.restaurant.id} option={option} brief={state.brief} />
      ))}
      <button
        onClick={onMore}
        disabled={busy || !canMore}
        className="w-full rounded-xl border border-stone-300 bg-white py-2.5 text-sm font-semibold hover:border-stone-500 disabled:opacity-50"
      >
        {busy ? "Finding…" : canMore ? "Show other carts" : "That's all the other carts for this brief"}
      </button>
    </section>
  );
}

function CartOption({ option, brief }) {
  const { askBeforeSwitching, refreshCart } = useCart();
  const { location } = useDeliveryLocation();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const r = option.restaurant;
  const me = option.people[0];

  async function use() {
    setBusy(true);
    setError("");
    try {
      // Side effects inside the action, so "Discard it and continue?" (a retry) also lands on the cart.
      await askBeforeSwitching(async (replace) => {
        await apiPost("/api/assistant/use", {
          brief,
          restaurant_id: r.id,
          dishes: me.dishes.map((d) => ({ menu_item_id: d.menu_item_id, qty: d.qty })),
          delivery_label: location.label.slice(0, 80),
          delivery_spot_id: location.spotId ?? null,
          delivery_lat: location.lat,
          delivery_lng: location.lng,
          replace_current: replace,
        });
        await refreshCart();
        navigate("/cart");
      }, "use this cart");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-lg font-extrabold">{r.name}</h3>
          <p className="flex flex-wrap items-center gap-x-2 text-xs text-stone-500">
            <RatingBadge rating={r.rating} />
            <span>{r.eta_label}</span>
            <span>· {r.cuisines.slice(0, 2).join(", ")}</span>
          </p>
          <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1.5" />
        </div>
        <div className="text-right">
          <p className="text-lg font-extrabold">{formatRupees(option.total)}</p>
          <p className="text-xs text-green-700">within your {formatRupees(brief.budget)}</p>
        </div>
      </div>
      <ul className="mt-3 space-y-1">
        {me.dishes.map((d) => (
          <li key={d.menu_item_id} className="flex items-start gap-1.5 text-sm text-stone-700">
            <VegDot isVeg={d.is_veg} className="mt-0.5" />
            <span className="min-w-0 flex-1">
              {d.qty} × {d.name}
            </span>
            <span className="text-stone-500">{formatRupees(d.price * d.qty)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-stone-500">Total includes delivery, platform fee and GST. {option.why}</p>
      <button
        onClick={use}
        disabled={busy}
        className="mt-3 w-full rounded-xl bg-brand-500 py-2.5 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
      >
        {busy ? "Making your cart…" : "Use this cart"}
      </button>
      {error && (
        <p className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </article>
  );
}

/** A squad brief: start the normal squad lobby with my brief as my preferences. The chat stays
 * open and shows the invite (onMade gets the code, the spot and the deadline's label). */
function MakeSquad({ brief, onMade }) {
  const { startLobby, askBeforeSwitching, refreshCart } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function make() {
    setBusy(true);
    setError("");
    const choice = brief.by ? { kind: "custom", time: brief.by, label: "Apka AI time" } : { kind: "none" };
    try {
      // Everything inside the action, so "Discard it and continue?" (a retry) also shows the invite.
      await askBeforeSwitching(async (replace) => {
        const lobby = await startLobby(replace, choice);
        const view = await apiPatch(`/api/carts/${lobby.code}/prefs`, {
          budget: brief.budget,
          diet: brief.veg ? "veg" : "nonveg",
          cravings: `${brief.food} ${brief.mood}`.trim().slice(0, 100),
        });
        await refreshCart();
        onMade({ code: view.code, spot: view.delivery_label, due: view.group_deadline?.deadline?.due_label ?? null });
      }, "start a squad with Apka AI");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <h2 className="font-bold">Make the squad</h2>
      <p className="mt-1 text-sm text-stone-600">
        I'll start a squad with your preferences (your budget stays private). Share the code; when friends have added
        theirs, tap “Plan our order” and the plan updates itself if anyone changes their mind.
      </p>
      <button
        onClick={make}
        disabled={busy}
        className="mt-3 w-full rounded-xl bg-brand-500 py-2.5 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
      >
        {busy ? "Starting…" : "Make the squad"}
      </button>
      {error && (
        <p className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
