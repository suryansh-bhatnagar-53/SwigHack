// The squad's deadline: the EARLIEST member deadline, whose it is, and the 🟢🟠🔴 badge for
// the cart's restaurant against it. Plus the red warning strip every member sees when the
// order is in trouble ("Food would arrive after Riya's deadline..."). All words come from the
// backend (cart.group_deadline, cart.warning), worked out with the server clock.
import { useNeedBy } from "../../context/NeedByContext.jsx";
import DeadlineBadge from "../discovery/DeadlineBadge.jsx";
import { AlertIcon, ClockIcon } from "../ui/Icons.jsx";

export default function SquadDeadline({ cart }) {
  const { openNeedByPicker } = useNeedBy();
  const owner = cart.group_deadline;
  const myId = cart.members.find((m) => m.is_me)?.user_id;
  const isSquad = cart.members.length > 1;
  const restaurant = cart.restaurant; // null in a squad lobby (no restaurant picked yet)
  const canChange = cart.me.can_edit_items || cart.status === "lobby";

  let title;
  if (!owner) title = isSquad ? "No one in the squad has set a deadline" : "No deadline set";
  else {
    const whose = owner.user_id === myId ? "yours" : `${owner.name}'s`;
    title = `${isSquad ? "Squad deadline" : "Deadline"}: ${owner.deadline.due_label} · ${whose} (${owner.deadline.label})`;
  }

  return (
    <div className="space-y-2">
      {cart.warning && (
        <p className="flex gap-2 rounded-2xl bg-red-50 px-3 py-2 text-sm font-medium text-red-800 ring-1 ring-red-200" role="alert">
          <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{cart.warning}</span>
        </p>
      )}
      <div className="rounded-2xl bg-white px-3 py-2.5 text-sm shadow-sm ring-1 ring-stone-200">
        <div className="flex items-start gap-3">
          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
            <ClockIcon className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1" aria-live="polite">
            <p className="font-semibold">{title}</p>
            <p className="text-xs text-stone-500">
              {owner ? `${owner.deadline.message} · ` : ""}
              {isSquad ? "the earliest deadline in the squad counts · " : ""}updated {cart.now_label}
            </p>
          </div>
          {canChange && (
            <button onClick={openNeedByPicker} className="shrink-0 text-sm font-semibold text-brand-600 hover:underline">
              Change mine
            </button>
          )}
        </div>
        {restaurant?.is_open && restaurant.badge && (
          <DeadlineBadge badge={restaurant.badge} label={restaurant.badge_label} className="mt-2" />
        )}
      </div>
    </div>
  );
}
