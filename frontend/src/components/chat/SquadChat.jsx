// The squad chat itself (21 Dec): the lines, the quick replies and the box to type in.
// ChatDock.jsx puts it in a side panel (1280px+) or a bottom sheet. Lines come from the cart poll
// (CartContext, every 2.5 s); the app's own lines ("Riya joined") are grey and centred.
// While this panel is on screen (and its tab visible), everything in it counts as read (NotificationsContext).
import { useEffect, useId, useRef, useState } from "react";
import { useCart } from "../../context/CartContext.jsx";
import { useNotifications } from "../../context/NotificationsContext.jsx";
import { lastChatId } from "../../lib/chatFeed.js";

const MAX_LENGTH = 300; // the server's limit too (services/squad_chat.py)

export default function SquadChat({ chat }) {
  const { sendChat } = useCart();
  const { markChatRead } = useNotifications();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const list = useRef(null);
  const atBottom = useRef(true); // follow new lines only if I haven't scrolled up to read older ones
  const inputId = useId();
  const newest = lastChatId(chat);

  // Lines count as read only while this page is really on screen: a chat panel in a background
  // tab or a minimised window hasn't been seen, so it must not clear the "new" count. When the
  // page comes back into view, what's in the panel counts as read.
  useEffect(() => {
    function markIfSeen() {
      if (document.visibilityState === "visible") markChatRead(chat.code, newest);
    }
    markIfSeen();
    document.addEventListener("visibilitychange", markIfSeen);
    return () => document.removeEventListener("visibilitychange", markIfSeen);
  }, [chat.code, newest, markChatRead]);

  useEffect(() => {
    if (atBottom.current && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [newest]);

  function onScroll() {
    const box = list.current;
    atBottom.current = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  }

  async function send(message) {
    setBusy(true);
    setError("");
    try {
      await sendChat(chat.code, message);
      atBottom.current = true; // show my own message
      return true;
    } catch (err) {
      setError(err.message); // e.g. "One message a second, please."
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    const sent = text;
    if (!sent.trim()) return;
    // Empty the box at once, so the next message can be typed while this one is sending
    // (emptying it afterwards wiped words typed in between). Refused → the words come back,
    // unless something new was typed meanwhile.
    setText("");
    if (!(await send({ kind: "text", text: sent }))) setText((now) => (now === "" ? sent : now));
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <ol ref={list} onScroll={onScroll} className="min-h-0 flex-1 space-y-2 overflow-y-auto py-2" aria-label="Squad chat messages" aria-live="polite">
        {chat.messages.length === 0 && <li className="py-6 text-center text-sm text-stone-500">No messages yet. Say hi to your squad!</li>}
        {chat.messages.map((m) => (
          <Line key={m.id} message={m} />
        ))}
      </ol>

      {chat.can_post ? (
        <div className="space-y-2 border-t border-stone-100 pt-2">
          <div className="flex flex-wrap gap-1.5">
            {chat.quick_replies.map((q) => (
              <button
                key={q.key}
                onClick={() => send({ kind: "quick", quick: q.key })}
                disabled={busy}
                className="rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 hover:bg-brand-100 disabled:opacity-50"
              >
                {q.label}
              </button>
            ))}
          </div>
          <form onSubmit={submit} className="flex gap-2">
            <label htmlFor={inputId} className="sr-only">
              Message your squad
            </label>
            <input
              id={inputId}
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={MAX_LENGTH}
              placeholder="Message your squad"
              autoComplete="off"
              className="min-w-0 flex-1 rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!text.trim() /* not "busy": the box empties on send, so nothing goes twice */}
              className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
            >
              Send
            </button>
          </form>
          {text.length > MAX_LENGTH - 50 && (
            <p className="text-right text-xs text-stone-500">
              {text.length}/{MAX_LENGTH}
            </p>
          )}
          {error && (
            <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
              {error}
            </p>
          )}
        </div>
      ) : (
        <p className="border-t border-stone-100 pt-2 text-center text-xs text-stone-500">{chat.post_blocked_reason}</p>
      )}
    </div>
  );
}

function Line({ message }) {
  if (message.kind === "event") {
    return (
      <li className="px-2 text-center">
        <span className="inline-block rounded-full bg-stone-100 px-3 py-1 text-xs text-stone-600">
          {message.text} <span className="text-stone-400">· {message.time_label}</span>
        </span>
      </li>
    );
  }
  const mine = message.is_mine;
  return (
    <li className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[80%] ${mine ? "text-right" : ""}`}>
        {!mine && <p className="px-1 text-xs font-semibold text-stone-500">{message.author_name}</p>}
        <p
          className={`rounded-2xl px-3 py-2 text-left text-sm break-words ${
            mine ? "rounded-br-md bg-brand-500 text-white" : "rounded-bl-md bg-stone-100 text-stone-800"
          } ${message.kind === "quick" ? "font-semibold" : ""}`}
        >
          {message.text}
        </p>
        <p className="px-1 text-[11px] text-stone-400">{message.time_label}</p>
      </div>
    </li>
  );
}
