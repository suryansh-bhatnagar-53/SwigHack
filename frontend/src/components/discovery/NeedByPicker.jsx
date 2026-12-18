// "Need it by when?" sheet: a hostel gate, the next class, a time you pick, or no deadline.
// We only save the choice; the backend works out the actual time and how long is left.
// If I'm in an open cart or a squad lobby, my deadline in that squad changes too (PATCH /api/carts/{code}/me).
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { useNeedBy } from "../../context/NeedByContext.jsx";
import { formatHhmm } from "../../lib/format.js";
import BottomSheet from "../ui/BottomSheet.jsx";

export default function NeedByPicker() {
  const { campus, location } = useDeliveryLocation();
  const { needBy, setNeedBy, needByPickerOpen, closeNeedByPicker } = useNeedBy();
  const { cart, updateMyDeadline } = useCart();
  const [customTime, setCustomTime] = useState(needBy.kind === "custom" ? needBy.time : "");
  const [error, setError] = useState("");

  if (!campus) return null;

  const inOpenCart = cart?.status === "open" || cart?.status === "lobby"; // a lobby has deadlines too (Phase 6.7)

  async function choose(next) {
    setError("");
    if (inOpenCart) {
      try {
        await updateMyDeadline(next); // the squad deadline (earliest) is worked out again on the server
      } catch (err) {
        setError(err.message);
        return; // keep the sheet open so the message is seen
      }
    }
    setNeedBy(next);
    closeNeedByPicker();
  }

  function close() {
    setError("");
    closeNeedByPicker();
  }

  function submitCustomTime(event) {
    event.preventDefault();
    if (customTime) choose({ kind: "custom", time: customTime }); // <input type="time"> gives "21:30"
  }

  const hostels = campus.spots.filter((s) => s.gate_closes);

  return (
    <BottomSheet open={needByPickerOpen} onClose={close} title="Need it by when?">
      <p className="text-sm text-stone-500">
        We'll mark which restaurants can deliver in time.
        {inOpenCart && cart.members.length > 1 && ` This also updates your deadline in ${cart.host_name}'s squad.`}
      </p>
      {error && (
        <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}

      <h3 className="mt-4 text-xs font-bold uppercase tracking-wide text-stone-500">🏠 Before my hostel gate closes</h3>
      <ul className="mt-2 divide-y divide-stone-100 overflow-hidden rounded-2xl ring-1 ring-stone-200">
        {hostels.map((spot) => (
          <li key={spot.id}>
            <Option
              selected={needBy.kind === "gate" && needBy.spotId === spot.id}
              onClick={() => choose({ kind: "gate", spotId: spot.id })}
              title={spot.name}
              subtitle={`Gate closes ${formatHhmm(spot.gate_closes)}${location?.spotId === spot.id ? " · delivering here" : ""}`}
            />
          </li>
        ))}
      </ul>

      <h3 className="mt-5 text-xs font-bold uppercase tracking-wide text-stone-500">🎓 Before my next class</h3>
      <div className="mt-2 overflow-hidden rounded-2xl ring-1 ring-stone-200">
        <Option
          selected={needBy.kind === "class"}
          onClick={() => choose({ kind: "class" })}
          title="Next class"
          subtitle={`Food arrives ${campus.minutes_before_class} min before it starts`}
        />
      </div>

      <form onSubmit={submitCustomTime} className="mt-5">
        <label htmlFor="need-by-time" className="text-xs font-bold uppercase tracking-wide text-stone-500">
          ⏰ By a time I choose
        </label>
        <div className="mt-2 flex gap-2">
          <input
            id="need-by-time"
            type="time"
            value={customTime}
            onChange={(e) => setCustomTime(e.target.value)}
            className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!customTime}
            className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            Use
          </button>
        </div>
      </form>

      <button
        onClick={() => choose({ kind: "none" })}
        className="mt-5 w-full rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50"
      >
        No deadline{needBy.kind === "none" ? " ✓" : ""}
      </button>
    </BottomSheet>
  );
}

function Option({ selected, onClick, title, subtitle }) {
  return (
    <button onClick={onClick} className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-stone-50">
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{title}</span>
        <span className="block text-xs text-stone-500">{subtitle}</span>
      </span>
      {selected && <span className="font-bold text-brand-600">✓</span>}
    </button>
  );
}
