// Manual pay (squads only): members pay the host their share OUTSIDE the app (their own UPI
// app, or cash), then tap "I've paid"; the host ticks "Received ✓". SquadSync only records it.
// No UPI links or QR codes on purpose: those would start a real payment.
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import { formatRupees } from "../../lib/format.js";
import UpiField from "./UpiField.jsx";

const SIMULATED = "Payment simulated for prototype: SquadSync never moves money.";

export default function PayPanel({ cart }) {
  const mine = cart.bill.shares.find((s) => s.is_me);
  return (
    <section className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200" aria-label="Paying the host">
      <h2 className="font-bold">💸 Settle up</h2>
      {cart.pay_notice && (
        <p className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900 ring-1 ring-amber-200" role="alert">
          {cart.pay_notice}
        </p>
      )}
      {cart.me.is_host ? <HostChecklist cart={cart} /> : <MemberPay cart={cart} share={mine} />}
      <p className="text-xs text-stone-400">{SIMULATED}</p>
    </section>
  );
}

function useRun() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function ErrorLine({ error }) {
  if (!error) return null;
  return (
    <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
      {error}
    </p>
  );
}

/** A member: "Pay ₹X to Riya", her UPI ID with Copy, and "I've paid". */
function MemberPay({ cart, share }) {
  const { markPaid } = useCart();
  const { busy, error, run } = useRun();
  const host = cart.host_name;

  if (cart.status !== "locked") {
    return (
      <p className="text-sm text-stone-600">
        Your share so far is <b>{formatRupees(share.pays)}</b>. You'll pay {host} once they lock the cart and the bill
        is final.
      </p>
    );
  }
  if (share.pays === 0) {
    return <p className="text-sm text-stone-600">You didn't add anything, so you have nothing to pay.</p>;
  }
  if (share.pay_status === "received") {
    return (
      <p className="rounded-xl bg-green-50 px-3 py-2 text-sm font-semibold text-green-800 ring-1 ring-green-200">
        ✅ {host} has received your {formatRupees(share.pays)}.
      </p>
    );
  }

  // Paid before the bill changed? Then only the difference is still to pay (the notice explains).
  const paidBefore = share.pay_status === "pending" ? share.marked_share : null;
  const stillToPay = paidBefore === null ? share.pays : share.pays - paidBefore;

  return (
    <div className="space-y-3">
      <p className="text-lg font-extrabold">
        {stillToPay > 0
          ? `Pay ${formatRupees(stillToPay)} ${paidBefore === null ? "" : "more "}to ${host}`
          : "You've already paid your share"}
      </p>
      {cart.host_upi_id ? (
        <UpiCopy upiId={cart.host_upi_id} />
      ) : (
        <p className="text-sm text-stone-600">
          {host} hasn't added a UPI ID yet. Ask them for it, or pay in cash.
        </p>
      )}
      {share.pay_status === "marked_paid" ? (
        <p className="rounded-xl bg-stone-100 px-3 py-2 text-sm text-stone-700">
          ✓ You've marked {formatRupees(share.marked_share ?? share.pays)} as paid. Waiting for {host} to confirm.
        </p>
      ) : (
        <button
          onClick={() => run(markPaid)}
          disabled={busy || !cart.me.can_mark_paid}
          className="w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          {busy ? "Saving…" : "I've paid"}
        </button>
      )}
      <ErrorLine error={error} />
    </div>
  );
}

function UpiCopy({ upiId }) {
  const [copied, setCopied] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(upiId);
      setCopied("Copied!");
    } catch {
      setCopied("Couldn't copy: select the ID and copy it by hand.");
    }
    setTimeout(() => setCopied(""), 2500);
  }
  return (
    <div>
      <div className="flex items-center gap-2 rounded-xl bg-stone-50 px-3 py-2 ring-1 ring-stone-200">
        <span className="min-w-0 flex-1">
          <span className="block text-xs text-stone-500">UPI ID</span>
          <span className="block select-all truncate font-mono text-sm font-semibold">{upiId}</span>
        </span>
        <button
          onClick={copy}
          className="shrink-0 rounded-lg px-3 py-1.5 text-sm font-semibold text-brand-600 ring-1 ring-brand-200 hover:bg-brand-50"
        >
          Copy UPI ID
        </button>
      </div>
      <p className="mt-1 text-xs text-stone-500" aria-live="polite">
        {copied || "Paste it into your own UPI app to pay."}
      </p>
    </div>
  );
}

const STATUS_TEXT = {
  pending: "Not paid yet",
  marked_paid: "Says they've paid",
  received: "Received ✓",
};

/** The host: my UPI ID, then a checklist of who has paid me. */
function HostChecklist({ cart }) {
  const { markReceived } = useCart();
  const { busy, error, run } = useRun();
  const others = cart.bill.shares.filter((s) => !s.is_host);
  const owed = others.reduce((sum, s) => sum + s.pays, 0);
  const received = others.filter((s) => s.pay_status === "received").reduce((sum, s) => sum + s.pays, 0);

  return (
    <div className="space-y-3">
      <UpiField hint="Your squad sees this, to pay you their share from their own UPI app." />

      {cart.status !== "locked" ? (
        <p className="text-sm text-stone-600">
          Lock the cart to make the bill final. Then everyone can pay you, and you tick them off here.
        </p>
      ) : (
        <>
          <p className="text-sm font-semibold">
            Collected {formatRupees(received)} of {formatRupees(owed)}
          </p>
          <ul className="divide-y divide-stone-100 rounded-xl ring-1 ring-stone-200">
            {others.map((share) => (
              <li key={share.user_id} className="flex items-center gap-3 px-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">
                    {share.name} · {formatRupees(share.pays)}
                  </p>
                  <p className={`text-xs ${share.pay_status === "received" ? "font-semibold text-ok-500" : "text-stone-500"}`}>
                    {share.pays === 0 ? "Nothing to pay" : STATUS_TEXT[share.pay_status]}
                    {share.pay_status === "pending" &&
                      share.marked_share !== null &&
                      share.marked_share !== share.pays &&
                      ` · had paid ${formatRupees(share.marked_share)} before the bill changed`}
                  </p>
                </div>
                {share.pays > 0 &&
                  (share.pay_status === "received" ? (
                    <button
                      onClick={() => run(() => markReceived(share.user_id, false))}
                      disabled={busy || !cart.me.can_mark_received}
                      className="shrink-0 rounded-lg px-3 py-1.5 text-sm font-semibold text-stone-500 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50"
                    >
                      Undo
                    </button>
                  ) : (
                    <button
                      onClick={() => run(() => markReceived(share.user_id, true))}
                      disabled={busy || !cart.me.can_mark_received}
                      className="shrink-0 rounded-lg bg-ok-500 px-3 py-1.5 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    >
                      Received ✓
                    </button>
                  ))}
              </li>
            ))}
          </ul>
        </>
      )}
      <ErrorLine error={error} />
    </div>
  );
}
