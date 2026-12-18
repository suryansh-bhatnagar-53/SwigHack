// C2: a private, friendly warning when MY share (fees + GST included, the bill's own maths) goes
// over the budget I gave in the squad lobby. The backend writes the words (cart.budget_note) and
// sends them only to me. It never blocks adding dishes.
import { AlertIcon } from "../ui/Icons.jsx";

export default function BudgetNote({ cart, className = "" }) {
  if (!cart?.budget_note) return null;
  return (
    <p
      className={`flex items-start gap-2 rounded-xl bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900 ring-1 ring-amber-200 ${className}`}
      role="status"
    >
      <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>
        {cart.budget_note} <span className="font-normal text-amber-800">Only you see this.</span>
      </span>
    </p>
  );
}
