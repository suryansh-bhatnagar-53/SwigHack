// "Split this dish": only the person who added it can open this (the server checks too).
// They pick who shares the cost; they themselves are always included.
import { useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import BottomSheet from "../ui/BottomSheet.jsx";

export default function ShareSheet({ item, members, onClose }) {
  const { setSharing } = useCart();
  // Start from the current split; a dish that isn't shared yet starts with everyone ticked.
  const [selected, setSelected] = useState(
    () => new Set(item.is_shared ? item.shared_with : members.map((m) => m.user_id)),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function toggle(userId) {
    const next = new Set(selected);
    if (next.has(userId)) next.delete(userId);
    else next.add(userId);
    setSelected(next);
  }

  async function save(isShared) {
    setBusy(true);
    setError("");
    try {
      await setSharing(item, isShared, [...selected]);
      onClose();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  const others = [...selected].filter((id) => id !== item.added_by_id).length;

  return (
    <BottomSheet open onClose={onClose} title={`Split ${item.name}`}>
      <p className="text-sm text-stone-500">Who shares this dish? Each person pays an equal part (worked out in Phase 5).</p>
      <ul className="mt-4 divide-y divide-stone-100 overflow-hidden rounded-2xl ring-1 ring-stone-200">
        {members.map((m) => {
          const isAdder = m.user_id === item.added_by_id;
          return (
            <li key={m.user_id}>
              <label className="flex cursor-pointer items-center gap-3 px-4 py-3 hover:bg-stone-50">
                <Avatar name={m.name} className="h-8 w-8 text-xs" />
                <span className="min-w-0 flex-1">
                  <span className="block font-medium">
                    {m.name}
                    {m.is_me ? " (you)" : ""}
                  </span>
                  {isAdder && <span className="block text-xs text-stone-500">Added it, so always pays a part</span>}
                </span>
                <input
                  type="checkbox"
                  className="h-5 w-5 accent-brand-500"
                  checked={isAdder || selected.has(m.user_id)}
                  disabled={isAdder}
                  onChange={() => toggle(m.user_id)}
                />
              </label>
            </li>
          );
        })}
      </ul>

      {error && (
        <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}

      <div className="mt-5 grid grid-cols-2 gap-2">
        <button
          onClick={() => (item.is_shared ? save(false) : onClose())}
          disabled={busy}
          className="rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50 disabled:opacity-50"
        >
          {item.is_shared ? "Stop splitting" : "Cancel"}
        </button>
        <button
          onClick={() => save(true)}
          disabled={busy || others === 0}
          className="rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          Split {others + 1} ways
        </button>
      </div>
    </BottomSheet>
  );
}
