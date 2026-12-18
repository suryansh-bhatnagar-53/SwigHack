// The bill: item total, fees, GST (to the paisa), rounding and the total, then who pays what.
// Every number comes from the backend (services/bill_split.py); nothing is added up here.
// Open cart: an estimate. Locked cart: the frozen bill everyone pays against.
import { formatPaise, formatRupees } from "../../lib/format.js";

export default function BillCard({ bill, isSquad }) {
  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200" aria-label="Bill">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="font-bold">Bill</h2>
        {bill.frozen ? (
          <span className="rounded-full bg-stone-800 px-2.5 py-0.5 text-xs font-bold text-white">
            🔒 Final{bill.version > 1 ? ` · updated (v${bill.version})` : ""}
          </span>
        ) : (
          <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-bold text-amber-800 ring-1 ring-amber-200">
            Estimate
          </span>
        )}
      </div>
      {!bill.frozen && <p className="text-xs text-stone-500">It can change until the host locks the cart.</p>}

      <dl className="mt-3 space-y-1 text-sm">
        {bill.lines.map((line) => (
          <div key={line.label} className="flex justify-between gap-3">
            <dt className="text-stone-600">{line.label}</dt>
            <dd className="tabular-nums">{formatPaise(line.paise, { sign: line.label === "Rounding" })}</dd>
          </div>
        ))}
        <div className="flex justify-between gap-3 border-t border-stone-200 pt-2 text-base font-extrabold">
          <dt>Total</dt>
          <dd className="tabular-nums">{formatRupees(bill.total)}</dd>
        </div>
      </dl>

      {isSquad && <WhoPaysWhat bill={bill} />}
    </section>
  );
}

/** Each person: what they pay, and how it was worked out (food + fees & GST + rounding). */
function WhoPaysWhat({ bill }) {
  return (
    <div className="mt-4 border-t border-stone-200 pt-3">
      <h3 className="text-sm font-bold">Who pays what</h3>
      <ul className="mt-2 space-y-2">
        {bill.shares.map((share) => (
          <li key={share.user_id} className="text-sm">
            <div className="flex justify-between gap-3">
              <span className="font-semibold">
                {share.name}
                {share.is_me && <span className="font-medium text-stone-500"> (you)</span>}
                {share.is_host && <span className="font-medium text-stone-500"> · host</span>}
              </span>
              <span className="font-bold tabular-nums">{formatRupees(share.pays)}</span>
            </div>
            <p className="text-xs text-stone-500 tabular-nums">
              {share.pays === 0 && share.food_paise === 0
                ? "Added nothing, so pays nothing"
                : `Food ${formatPaise(share.food_paise)} + fees & GST ${formatPaise(share.extras_paise)}` +
                  (share.rounding_paise ? ` · rounding ${formatPaise(share.rounding_paise, { sign: true })}` : "")}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-stone-500">
        Shared dishes are split equally between the people sharing them. Fees and GST are shared in proportion to
        each person's food. Everyone else rounds down to whole rupees; the host covers the rounding.
      </p>
    </div>
  );
}
