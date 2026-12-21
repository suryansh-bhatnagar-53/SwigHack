// Where the squad chat sits on a page (21 Dec):
//  - 1280px and wider (xl): <ChatSide> puts it in a panel beside the page, always open.
//  - narrower: <ChatButton> is a "Squad chat · 2 new" row that opens it in a bottom sheet
//    (a centred dialog from 768px). The tracking page always uses the button (map | details already).
// Both show nothing unless the chat the poll carries is THIS page's squad (`code`).
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useSearchParams } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { useNotifications } from "../../context/NotificationsContext.jsx";
import BottomSheet from "../ui/BottomSheet.jsx";
import { ChatIcon } from "../ui/Icons.jsx";
import SquadChat from "./SquadChat.jsx";

const WIDE_QUERY = "(min-width: 1280px)"; // Tailwind's xl

function useIsWide() {
  const [wide, setWide] = useState(() => window.matchMedia(WIDE_QUERY).matches);
  useEffect(() => {
    const query = window.matchMedia(WIDE_QUERY);
    const update = () => setWide(query.matches);
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return wide;
}

/** The chat for this page's squad, or null. */
function useSquadChat(code) {
  const { chat } = useCart();
  return chat && chat.code === code ? chat : null;
}

/** xl: the page on the left, the chat panel on the right. Narrower (or no chat): just the page. */
export function ChatSide({ code, children }) {
  const chat = useSquadChat(code);
  const wide = useIsWide();
  const side = Boolean(chat) && wide;
  // The same elements either way, so the page underneath never re-mounts (and keeps what's typed).
  return (
    <div className={side ? "flex items-start gap-4" : undefined}>
      <div className={side ? "min-w-0 flex-1" : undefined}>{children}</div>
      {side && (
        <aside
          className="sticky top-24 flex h-[calc(100dvh-8rem)] min-h-[420px] w-[360px] shrink-0 flex-col rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200"
          aria-label="Squad chat"
        >
          <h2 className="flex items-center gap-2 border-b border-stone-100 pb-2 font-bold">
            <ChatIcon className="h-5 w-5 text-brand-600" /> Squad chat
            <span className="truncate text-sm font-medium text-stone-500">· {chat.title}</span>
          </h2>
          <div className="min-h-0 flex-1">
            <SquadChat chat={chat} />
          </div>
        </aside>
      )}
    </div>
  );
}

/** Narrower than xl (or always, with `always`): a row that opens the chat in a sheet. */
export function ChatButton({ code, always = false }) {
  const chat = useSquadChat(code);
  const wide = useIsWide();
  const { chatUnreadCount } = useNotifications();
  const [open, setOpen] = useState(false);
  const [params, setParams] = useSearchParams();

  // The bell's "New message" note links here with ?chat=open.
  const asked = params.get("chat") === "open";
  useEffect(() => {
    if (!asked || !chat) return; // wait for the first poll
    if (always || !wide) setOpen(true); // (xl: the side panel is already open)
    const rest = new URLSearchParams(params);
    rest.delete("chat");
    setParams(rest, { replace: true });
  }, [asked, chat, always, wide, params, setParams]);

  if (!chat || (wide && !always)) return null;
  const last = chat.messages[chat.messages.length - 1];
  const preview = !last ? "Say hi to your squad" : last.kind === "event" ? last.text : `${last.is_mine ? "You" : last.author_name}: ${last.text}`;

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="flex w-full items-center gap-3 rounded-2xl bg-white p-3 text-left shadow-sm ring-1 ring-stone-200 hover:bg-stone-50"
      >
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
          <ChatIcon className="h-5 w-5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-bold">Squad chat</span>
          <span className="block truncate text-sm text-stone-500">{preview}</span>
        </span>
        {chatUnreadCount > 0 ? (
          <span className="shrink-0 rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold text-white">
            {chatUnreadCount > 9 ? "9+" : chatUnreadCount} new
          </span>
        ) : (
          <span className="shrink-0 text-sm font-semibold text-brand-600">Open</span>
        )}
      </button>
      {/* Into <body>: on the tracking page the button sits inside the details panel
          (`relative z-10`), which would otherwise keep the sheet under the bottom nav. */}
      {createPortal(
        <BottomSheet open={open} onClose={() => setOpen(false)} title={`Squad chat · ${chat.title}`} wide>
          <div className="h-[min(60dvh,560px)]">
            <SquadChat chat={chat} />
          </div>
        </BottomSheet>,
        document.body,
      )}
    </>
  );
}
