// "You already have a cart from Tawa Tales. Discard it and join Riya's squad?"
// Opened by CartContext.askBeforeSwitching when the server answers 409 "already_in_cart".
// The server also says whether switching is allowed (e.g. not after you've marked your share
// paid); if not, we only explain why.
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import BottomSheet from "../ui/BottomSheet.jsx";

export default function SwitchCartDialog() {
  const { switchQuestion, closeSwitchQuestion } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!switchQuestion) return null;
  const { current, goal, retry } = switchQuestion;

  function close() {
    setError("");
    closeSwitchQuestion();
  }

  async function confirm() {
    setBusy(true);
    setError("");
    try {
      await retry();
      closeSwitchQuestion();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  // The host discards their cart (everyone in it loses it); a member just leaves their squad.
  const verb = current.is_host ? "Discard" : "Leave";
  let detail = "";
  if (!current.is_host) detail = ` You're in ${current.host_name}'s squad.`;
  else if (current.other_members > 0) {
    detail = ` ${current.other_members} ${current.other_members === 1 ? "friend is" : "friends are"} in it and will lose it too.`;
  }

  return (
    <BottomSheet open onClose={close} title="Switch carts?">
      <p className="text-stone-700">
        {current.is_lobby ? (
          <>You're already planning an order with a squad (no restaurant picked yet).</>
        ) : (
          <>
            You already have a cart from <strong>{current.restaurant_name}</strong>.
          </>
        )}
        {detail}
      </p>

      {current.can_switch ? (
        <>
          <p className="mt-2 font-semibold text-stone-800">
            {verb} it and {goal}?
          </p>
          {error && (
            <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
              {error}
            </p>
          )}
          <div className="mt-5 grid grid-cols-2 gap-2">
            <button
              onClick={close}
              className="rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50"
            >
              Keep my cart
            </button>
            <button
              onClick={confirm}
              disabled={busy}
              className="rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
            >
              {busy ? "Please wait…" : `${verb} & continue`}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">{current.blocked_reason}</p>
          <button
            onClick={close}
            className="mt-5 w-full rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white hover:bg-brand-600"
          >
            OK
          </button>
        </>
      )}
    </BottomSheet>
  );
}
