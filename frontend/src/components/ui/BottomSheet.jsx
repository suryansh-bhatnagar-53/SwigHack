// A panel that slides up from the bottom on phones, and shows as a centred dialog on desktop.
// Used for the location picker, "Sort & filter", the deadline picker and more.
// Closes on backdrop click, ✕ or Esc. `footer` stays visible under scrolling content.
import { useEffect } from "react";

export default function BottomSheet({ open, onClose, title, children, footer, wide = false }) {
  useEffect(() => {
    if (!open) return;
    const closeOnEsc = (event) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", closeOnEsc);
    document.body.style.overflow = "hidden"; // stop the page behind from scrolling
    return () => {
      window.removeEventListener("keydown", closeOnEsc);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center md:items-center md:p-4">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`sheet-in relative flex max-h-[90dvh] w-full flex-col rounded-t-3xl bg-white shadow-xl md:rounded-2xl ${
          wide ? "md:max-w-2xl" : "md:max-w-lg"
        }`}
      >
        <div className="mx-auto mt-3 h-1.5 w-10 rounded-full bg-stone-300 md:hidden" aria-hidden="true" />
        <div className="flex items-center justify-between gap-3 px-5 pt-3 pb-2 md:pt-5">
          <h2 className="text-lg font-bold">{title}</h2>
          <button
            onClick={onClose}
            className="grid h-8 w-8 place-items-center rounded-full text-stone-500 hover:bg-stone-100"
            aria-label="Close"
          >
            ✕
          </button>
        </div>
        <div className={`overflow-y-auto px-5 ${footer ? "pb-4" : "pb-[max(1.25rem,env(safe-area-inset-bottom))]"}`}>{children}</div>
        {footer && <div className="border-t border-stone-100 px-5 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">{footer}</div>}
      </div>
    </div>
  );
}
