// "Need it by when?" sheet (changed 18 Dec): the user's OWN saved times come first, like saved
// addresses ("Hostel curfew · 9:00 PM", one tap next time), then "add a time" (use once, or name it and
// save it), then the campus presets (hostel gates, next class), folded away and only near campus.
// We only save the choice; the backend works out the actual time and how long is left.
// If I'm in an open cart or a squad lobby, my deadline in that squad changes too (PATCH /api/carts/{code}/me).
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { useNeedBy } from "../../context/NeedByContext.jsx";
import { formatHhmm } from "../../lib/format.js";
import { LABEL_MAX, MAX_SAVED_TIMES, useSavedTimes } from "../../lib/useSavedTimes.js";
import BottomSheet from "../ui/BottomSheet.jsx";
import { CloseIcon } from "../ui/Icons.jsx";

const HEADING = "text-xs font-bold uppercase tracking-wide text-stone-500";
const INPUT = "min-w-0 rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none";

export default function NeedByPicker() {
  const { campus, location } = useDeliveryLocation();
  const { needBy, setNeedBy, campusDeadlinesOff, needByPickerOpen, closeNeedByPicker } = useNeedBy();
  const { cart, updateMyDeadline } = useCart();
  const { times, addTime, removeTime } = useSavedTimes();
  const [newTime, setNewTime] = useState("");
  const [newLabel, setNewLabel] = useState("");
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
    setNewTime("");
    setNewLabel("");
    closeNeedByPicker();
  }

  function close() {
    setError("");
    closeNeedByPicker();
  }

  // "Save & use": keep it in "My saved times" for next time. "Use once": just this time.
  function applyNewTime(save) {
    if (!newTime) return; // <input type="time"> gives "21:30"
    if (save) {
      const saved = addTime(newLabel || `By ${formatHhmm(newTime)}`, newTime);
      choose({ kind: "custom", time: saved.time, label: saved.label });
    } else {
      choose({ kind: "custom", time: newTime });
    }
  }

  const isChosen = (t) => needBy.kind === "custom" && needBy.time === t.time && needBy.label === t.label;
  const hostels = campus.spots.filter((s) => s.gate_closes);
  const campusChosen = needBy.kind === "gate" || needBy.kind === "class";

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

      <h3 className={`mt-4 ${HEADING}`}>My saved times</h3>
      {times.length === 0 ? (
        <p className="mt-2 rounded-2xl border border-dashed border-stone-300 px-4 py-3 text-sm text-stone-500">
          Nothing saved yet. Add the times you usually need food by (your hostel curfew, a lab class) and they'll
          be here, one tap away, next time.
        </p>
      ) : (
        <ul className="mt-2 divide-y divide-stone-100 overflow-hidden rounded-2xl ring-1 ring-stone-200">
          {times.map((t) => (
            <li key={t.id} className="flex items-center">
              <Option
                selected={isChosen(t)}
                onClick={() => choose({ kind: "custom", time: t.time, label: t.label })}
                title={t.label}
                subtitle={`By ${formatHhmm(t.time)} every day`}
              />
              <button
                onClick={() => removeTime(t.id)}
                className="px-4 py-3 text-stone-400 hover:text-red-600"
                aria-label={`Remove ${t.label}`}
              >
                <CloseIcon className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={(e) => { e.preventDefault(); applyNewTime(true); }} className="mt-5">
        <h3 className={HEADING}>Add a time</h3>
        <div className="mt-2 grid grid-cols-[1fr_auto] gap-2">
          <input
            type="text"
            value={newLabel}
            onChange={(e) => setNewLabel(e.target.value)}
            maxLength={LABEL_MAX}
            placeholder="Name it, e.g. Hostel curfew"
            aria-label="Name for this time"
            className={INPUT}
          />
          <input
            id="need-by-time"
            type="time"
            value={newTime}
            onChange={(e) => setNewTime(e.target.value)}
            aria-label="Time"
            className={INPUT}
          />
        </div>
        <div className="mt-2 flex gap-2">
          <button
            type="submit"
            disabled={!newTime}
            className="flex-1 rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            Save &amp; use
          </button>
          <button
            type="button"
            onClick={() => applyNewTime(false)}
            disabled={!newTime}
            className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50 disabled:opacity-50"
          >
            Use once
          </button>
        </div>
        {times.length >= MAX_SAVED_TIMES && (
          <p className="mt-1 text-xs text-stone-500">You can keep {MAX_SAVED_TIMES}; saving another replaces the oldest.</p>
        )}
      </form>

      {campusDeadlinesOff ? (
        <p className="mt-5 rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-900 ring-1 ring-sky-100">
          You're delivering far from campus, so hostel gate and class deadlines don't apply here. (They come
          back when you deliver to campus again.)
        </p>
      ) : (
        // Folded away by default (asked 18 Dec); open when one of them is the current choice.
        <details open={campusChosen} className="mt-5 rounded-2xl ring-1 ring-stone-200">
          <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-stone-700">
            Campus presets: {hostels.length} hostel gates, next class
          </summary>
          <div className="px-4 pb-4">
            <CampusChoices campus={campus} location={location} needBy={needBy} choose={choose} />
          </div>
        </details>
      )}

      <button
        onClick={() => choose({ kind: "none" })}
        className="mt-5 w-full rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50"
      >
        No deadline{needBy.kind === "none" ? " ✓" : ""}
      </button>
    </BottomSheet>
  );
}

// Hostel gates and "next class": only offered near campus.
function CampusChoices({ campus, location, needBy, choose }) {
  const hostels = campus.spots.filter((s) => s.gate_closes);
  return (
    <>
      <h3 className={`mt-1 ${HEADING}`}>Before my hostel gate closes</h3>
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

      <h3 className={`mt-5 ${HEADING}`}>Before my next class</h3>
      <div className="mt-2 overflow-hidden rounded-2xl ring-1 ring-stone-200">
        <Option
          selected={needBy.kind === "class"}
          onClick={() => choose({ kind: "class" })}
          title="Next class"
          subtitle={`Food arrives ${campus.minutes_before_class} min before it starts`}
        />
      </div>
    </>
  );
}

function Option({ selected, onClick, title, subtitle }) {
  return (
    <button onClick={onClick} className="flex w-full min-w-0 flex-1 items-center gap-3 px-4 py-3 text-left hover:bg-stone-50">
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{title}</span>
        <span className="block text-xs text-stone-500">{subtitle}</span>
      </span>
      {selected && <span className="font-bold text-brand-600">✓</span>}
    </button>
  );
}
