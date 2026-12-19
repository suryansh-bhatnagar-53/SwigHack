// The bell in the top bar: my squad/cart news (from NotificationsContext). Opening it marks all as read.
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useNotifications } from "../../context/NotificationsContext.jsx";
import { AlertIcon, BellIcon } from "../ui/Icons.jsx";
import RedCount from "./RedCount.jsx";

export default function NotificationBell() {
  const { notes, unreadIds, unreadCount, markAllSeen } = useNotifications();
  const [open, setOpen] = useState(false);
  const [newIds, setNewIds] = useState(new Set()); // what was unread when I opened it (shown bold)
  const box = useRef(null);

  // Close on a click outside or Escape.
  useEffect(() => {
    if (!open) return;
    const onClick = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function toggle() {
    if (!open) {
      setNewIds(unreadIds);
      markAllSeen();
    }
    setOpen(!open);
  }

  return (
    <div className="relative" ref={box}>
      <button
        onClick={toggle}
        className="relative grid h-9 w-9 place-items-center rounded-full text-stone-600 hover:bg-stone-100 hover:text-stone-900"
        aria-label={unreadCount ? `Notifications, ${unreadCount} new` : "Notifications"}
        aria-expanded={open}
      >
        <BellIcon className="h-5 w-5" />
        <RedCount count={unreadCount} className="-top-0.5 -right-0.5" />
      </button>

      {open && (
        // Phones: full width, right under the top bar (whatever its height: --topbar-h, see TopNav).
        <div className="fixed inset-x-3 top-(--topbar-h) z-40 rounded-2xl bg-white p-2 shadow-xl ring-1 ring-stone-200 md:absolute md:inset-x-auto md:top-full md:right-0 md:mt-2 md:w-80">
          <p className="px-2 pt-1 pb-2 text-sm font-bold">Notifications</p>
          {notes.length === 0 && <p className="px-2 pb-3 text-sm text-stone-500">Nothing new. Squad and order updates show up here.</p>}
          <ul className="space-y-1">
            {notes.map((n) => (
              <li key={n.id}>
                <Link
                  to={n.to}
                  onClick={() => setOpen(false)}
                  className={`flex gap-2 rounded-xl px-2 py-2 text-sm hover:bg-stone-50 ${newIds.has(n.id) ? "bg-brand-50/60" : ""}`}
                >
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${newIds.has(n.id) ? "bg-red-600" : "bg-transparent"}`} />
                  <span className="min-w-0 flex-1">
                    <span className={`flex items-center gap-1 ${newIds.has(n.id) ? "font-bold" : "font-semibold"}`}>
                      {n.alert && <AlertIcon className="h-3.5 w-3.5 shrink-0 text-red-600" />} {n.title}
                    </span>
                    <span className="block text-stone-500">{n.detail}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
