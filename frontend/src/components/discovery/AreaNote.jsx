// One line under the page title when the delivery pin is far from campus (UI Step 3), e.g.
// "Demo restaurants (fictional) near your pin." The backend picks the words (area_note).
import { PinIcon } from "../ui/Icons.jsx";

export default function AreaNote({ note }) {
  if (!note) return null;
  return (
    <p className="mb-3 flex items-start gap-2 rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-900 ring-1 ring-sky-100">
      <PinIcon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{note}</span>
    </p>
  );
}
