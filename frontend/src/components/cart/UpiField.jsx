// My UPI ID: where squad members send their share when I host. Saved on my account.
// The server only checks its shape (name@bank); SquadSync never moves money.
import { useState } from "react";
import { apiPatch } from "../../api/client.js";
import { useAuth } from "../../context/AuthContext.jsx";
import { useCart } from "../../context/CartContext.jsx";

export default function UpiField({ hint }) {
  const { user, setUser } = useAuth();
  const { refreshCart } = useCart();
  const saved = user?.upi_id ?? "";
  const [value, setValue] = useState(saved);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [justSaved, setJustSaved] = useState(false);
  const changed = value.trim() !== saved;

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const updated = await apiPatch("/api/me", { upi_id: value });
      setUser(updated);
      setValue(updated.upi_id ?? "");
      setJustSaved(true);
      refreshCart(); // the squad's cart view shows the host's UPI ID
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save}>
      <label htmlFor="upi-id" className="mb-1 block text-sm font-semibold text-stone-700">
        Your UPI ID
      </label>
      <div className="flex gap-2">
        <input
          id="upi-id"
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            setJustSaved(false);
          }}
          placeholder="name@bank"
          maxLength={100}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || !changed}
          className="shrink-0 rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          {busy ? "Saving…" : "Save"}
        </button>
      </div>
      {hint && <p className="mt-1 text-xs text-stone-500">{hint}</p>}
      {justSaved && !changed && <p className="mt-1 text-xs font-semibold text-ok-500">Saved.</p>}
      {error && (
        <p className="mt-1 text-xs font-semibold text-red-700" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
