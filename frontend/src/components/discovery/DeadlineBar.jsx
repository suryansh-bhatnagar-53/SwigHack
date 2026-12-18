// The strip above the list (and the menu): what deadline we're racing and how long is left,
// plus (on lists) how many places make it: "8 on time · 2 tight · 3 too late" (coloured dots).
// Every word and time here comes from the backend (`deadline`, `nowLabel`, each card's badge),
// worked out with the server clock; pages refetch every minute, so "min left" counts down by itself.
// In a squad, `squad` ({name, is_me}) says the deadline is the squad's earliest, and whose it is.
import { useNeedBy } from "../../context/NeedByContext.jsx";
import { AlertIcon, CapIcon, ClockIcon, GateIcon, SquadIcon } from "../ui/Icons.jsx";
import { StatusDot } from "./DeadlineBadge.jsx";

const KIND_ICON = { gate: GateIcon, class: CapIcon, custom: ClockIcon };

/** Count the badges of OPEN restaurants (closed ones already say "Closed now"). */
export function countBadges(restaurants) {
  const counts = { ok: 0, tight: 0, late: 0 };
  for (const r of restaurants) if (r.is_open && r.badge in counts) counts[r.badge] += 1;
  return counts;
}

export default function DeadlineBar({ deadline, squad, nowLabel, counts, showLate, onToggleLate }) {
  const { needBy, openNeedByPicker } = useNeedBy();

  // No deadline: nothing here; the "Need it by…" button in the top bar sets one (asked 18 Dec).
  if (needBy.kind === "none" && !squad) return null;
  if (!deadline) return null; // still loading

  let title;
  let detail;
  if (deadline.status === "upcoming") {
    title = `Need it by ${deadline.due_label}`;
    detail = `${deadline.label} · ${deadline.message} · updated ${nowLabel}`;
  } else if (deadline.status === "passed") {
    title = deadline.message;
    detail = "Pick another deadline to see who can still deliver.";
  } else {
    title = deadline.message;
    detail = "There's no class deadline right now.";
  }

  const KindIcon = KIND_ICON[deadline.kind] ?? ClockIcon;
  return (
    <div className="rounded-2xl border border-stone-200 bg-white px-4 py-3 shadow-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
          <KindIcon className="h-5 w-5" />
        </span>
        <div className="min-w-[180px] flex-1" aria-live="polite">
          {squad && (
            <p className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-brand-700">
              <SquadIcon className="h-3.5 w-3.5" /> Squad deadline · {squad.is_me ? "yours" : `${squad.name}'s`}
            </p>
          )}
          <p className="font-semibold">{title}</p>
          <p className="text-sm text-stone-600">{detail}</p>
        </div>
        <button
          onClick={openNeedByPicker}
          className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm font-semibold hover:border-stone-500"
        >
          Change
        </button>
      </div>

      {deadline.status === "passed" && (
        <p className="mt-2 flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" /> This deadline has already passed. Pick a later time to see what can still make it.
        </p>
      )}
      {counts && deadline.status === "upcoming" && (
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-stone-100 pt-2.5 text-sm text-stone-700">
          <span className="flex items-center gap-1.5">
            <StatusDot badge="ok" /> <b className="font-semibold">{counts.ok}</b> on time
          </span>
          <span className="flex items-center gap-1.5">
            <StatusDot badge="tight" /> <b className="font-semibold">{counts.tight}</b> tight
          </span>
          <span className="flex items-center gap-1.5">
            <StatusDot badge="late" /> <b className="font-semibold">{counts.late}</b> too late
          </span>
          {counts.late > 0 && onToggleLate && (
            <button onClick={onToggleLate} className="ml-auto font-semibold text-brand-600 hover:underline">
              {showLate ? "Hide them" : "Show them"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
