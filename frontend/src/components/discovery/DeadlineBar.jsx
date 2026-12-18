// The strip above the list (and the menu): what deadline we're racing and how long is left.
// Every word and time here comes from the backend (`deadline`, `nowLabel`), worked out with
// the server clock; the page refetches every minute, so "min left" counts down by itself.
// In a squad, `squad` ({name, is_me}) says the deadline is the squad's earliest, and whose it is.
import { useNeedBy } from "../../context/NeedByContext.jsx";

const KIND_EMOJI = { gate: "🏠", class: "🎓", custom: "⏰" };

const STATUS_STYLE = {
  upcoming: "bg-white ring-stone-200",
  passed: "bg-red-50 ring-red-200 text-red-800",
  none: "bg-amber-50 ring-amber-200 text-amber-900",
};

export default function DeadlineBar({ deadline, squad, nowLabel }) {
  const { needBy, openNeedByPicker } = useNeedBy();

  if (needBy.kind === "none" && !squad) {
    return (
      <button
        onClick={openNeedByPicker}
        className="flex w-full items-center gap-3 rounded-2xl border-2 border-dashed border-brand-200 bg-brand-50/60 px-3 py-2 text-left hover:bg-brand-50"
      >
        <span className="text-xl" aria-hidden="true">
          ⏰
        </span>
        <span className="min-w-0 flex-1 text-sm">
          <span className="block font-semibold text-brand-700">Need it by a certain time?</span>
          <span className="block text-xs text-stone-500">Hostel gate, next class, or a time you pick</span>
        </span>
        <span className="text-sm font-semibold text-brand-600">Set</span>
      </button>
    );
  }
  if (!deadline) return null; // still loading

  let title;
  let detail;
  if (deadline.status === "upcoming") {
    title = `Need by ${deadline.due_label} · ${deadline.label}`;
    detail = `${deadline.message} · updated ${nowLabel}`;
  } else if (deadline.status === "passed") {
    title = deadline.message;
    detail = "Pick another deadline to see who can still deliver.";
  } else {
    title = deadline.message;
    detail = "There's no class deadline right now.";
  }

  return (
    <div className={`flex items-center gap-3 rounded-2xl px-3 py-2 shadow-sm ring-1 ${STATUS_STYLE[deadline.status]}`}>
      <span className="text-xl" aria-hidden="true">
        {KIND_EMOJI[deadline.kind]}
      </span>
      <div className="min-w-0 flex-1 text-sm" aria-live="polite">
        {squad && (
          <p className="text-xs font-bold text-brand-700">
            👥 Squad deadline · {squad.is_me ? "yours" : `${squad.name}'s`}
          </p>
        )}
        <p className="font-semibold">{title}</p>
        <p className="text-xs opacity-80">{detail}</p>
      </div>
      <button onClick={openNeedByPicker} className="text-sm font-semibold text-brand-600 hover:underline">
        Change
      </button>
    </div>
  );
}
