// "Your preferences" in a squad lobby: max budget, veg / non-veg, cravings.
// The budget is private: others only see "✓ ready" (the server never sends it to them).
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import Chip from "../ui/Chip.jsx";
import VegDot from "../ui/VegDot.jsx";

const MAX_CRAVINGS = 100; // same limit as the backend (PrefsRequest)

export default function PrefsForm({ saved }) {
  const { savePrefs } = useCart();
  // Starts from what I saved before; polling doesn't overwrite what I'm typing.
  const [budget, setBudget] = useState(saved ? String(saved.budget) : "");
  const [diet, setDiet] = useState(saved?.diet ?? "");
  const [cravings, setCravings] = useState(saved?.cravings ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [justSaved, setJustSaved] = useState(false);

  const amount = Number(budget);
  const budgetOk = Number.isInteger(amount) && amount >= 50 && amount <= 5000;
  const unchanged = saved && saved.budget === amount && saved.diet === diet && saved.cravings === cravings.trim();

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await savePrefs({ budget: amount, diet, cravings: cravings.trim() });
      setJustSaved(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function edit(setter) {
    return (value) => {
      setter(value);
      setJustSaved(false);
    };
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <div>
        <h2 className="font-bold">Your preferences</h2>
        <p className="text-xs text-stone-500">Only you see your budget. The squad just sees "✓ ready".</p>
      </div>

      <div>
        <label htmlFor="prefs-budget" className="text-sm font-semibold">
          Max budget
        </label>
        <div className="mt-1 flex items-center gap-2">
          <span className="text-lg font-bold text-stone-500">₹</span>
          <input
            id="prefs-budget"
            type="number"
            inputMode="numeric"
            min={50}
            max={5000}
            value={budget}
            onChange={(e) => edit(setBudget)(e.target.value)}
            placeholder="250"
            className="w-32 rounded-xl border border-stone-300 px-3 py-2 text-lg focus:border-brand-500 focus:outline-none"
          />
          <span className="text-xs text-stone-500">your share, fees + GST included</span>
        </div>
        {budget !== "" && !budgetOk && <p className="mt-1 text-xs text-red-700">A whole number from ₹50 to ₹5000.</p>}
      </div>

      <fieldset>
        <legend className="text-sm font-semibold">I eat</legend>
        <div className="mt-1 flex gap-2">
          <Chip active={diet === "veg"} onClick={() => edit(setDiet)("veg")}>
            <span className="inline-flex items-center gap-1.5"><VegDot isVeg size={14} /> Veg only</span>
          </Chip>
          <Chip active={diet === "nonveg"} onClick={() => edit(setDiet)("nonveg")}>
            <span className="inline-flex items-center gap-1.5"><VegDot isVeg={false} size={14} /> Non-veg too</span>
          </Chip>
        </div>
      </fieldset>

      <div>
        <div className="flex items-baseline justify-between">
          <label htmlFor="prefs-cravings" className="text-sm font-semibold">
            Craving <span className="font-normal text-stone-500">(optional)</span>
          </label>
          <span className="text-xs text-stone-500">
            {cravings.length}/{MAX_CRAVINGS}
          </span>
        </div>
        <input
          id="prefs-cravings"
          value={cravings}
          maxLength={MAX_CRAVINGS}
          onChange={(e) => edit(setCravings)(e.target.value)}
          placeholder="e.g. momos, something spicy"
          className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 focus:border-brand-500 focus:outline-none"
        />
      </div>

      {error && (
        <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={busy || !budgetOk || !diet || unchanged}
          className="rounded-xl bg-brand-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          {busy ? "Saving…" : saved ? "Update" : "I'm ready"}
        </button>
        {(justSaved || unchanged) && (
          <span className="text-sm font-semibold text-ok-500" role="status">
            ✓ Saved
          </span>
        )}
      </div>
    </form>
  );
}
