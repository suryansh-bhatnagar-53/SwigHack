// The bell in the top bar and the red count on "Squad" (asked 18 Dec: no squad card beside the list).
// Notifications are not stored on the server: they are read from the cart we already poll every 2.5 s
// (CartContext). Each one has an id that changes when its news changes ("2 of 3 ready" → "3 of 3 ready"),
// so a new id = unread. The ids I've seen are kept in localStorage (`squadsync_seen_notes`).
//
// Squad chat (21 Dec): the chat's unread count = messages other people wrote after the newest line I
// read (`squadsync_chat_read`: "<my user id>:<squad code>" -> line id; the chat panel updates it while
// it's open). While there are unread messages the bell has one "New message" note for them.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useLocation } from "react-router";
import { useAuth } from "./AuthContext.jsx";
import { useCart } from "./CartContext.jsx";
import { unreadMessages } from "../lib/chatFeed.js";
import { formatRupees } from "../lib/format.js";

const SEEN_KEY = "squadsync_seen_notes";
const KEEP = 100; // only the newest ids are kept
const CHAT_READ_KEY = "squadsync_chat_read";
const KEEP_CHATS = 20; // squads remembered
const NotificationsContext = createContext(null);

/** The page that shows this squad's chat. */
export function chatPage(chat) {
  if (chat.status === "lobby") return "/squad";
  if (chat.status === "ordered" && chat.order_id) return `/orders/${chat.order_id}`;
  return "/cart";
}

/** One bell note for the chat's unread messages (null = nothing unread). Its id changes with every
 * new message, so the bell counts it again. `?chat=open` opens the chat on that page. */
export function chatNote(chat, unread) {
  if (!chat || unread.length === 0) return null;
  const newest = unread[unread.length - 1];
  const people = [...new Set(unread.map((m) => m.author_name))].join(", ");
  const text = newest.text.length > 80 ? `${newest.text.slice(0, 79)}…` : newest.text;
  return {
    id: `chat:${chat.code}:${newest.id}`,
    title: unread.length === 1 ? `New message from ${newest.author_name}` : `${unread.length} new messages from ${people}`,
    detail: `${newest.author_name}: ${text}`,
    to: `${chatPage(chat)}?chat=open`,
    squad: true,
  };
}

function readChatRead() {
  try {
    return JSON.parse(localStorage.getItem(CHAT_READ_KEY)) ?? {};
  } catch {
    return {};
  }
}

/** What's worth telling me about my cart/squad right now. `squad: true` ones also count on the Squad nav item. */
export function buildNotes(cart, liveOrder) {
  const notes = [];
  if (liveOrder) {
    notes.push({
      id: `order:${liveOrder.id}:${liveOrder.stage_label}`,
      title: `${liveOrder.restaurant_name}: ${liveOrder.stage_label}`,
      detail: `About ${liveOrder.minutes_left} min left`,
      to: `/orders/${liveOrder.id}`,
    });
  }
  if (!cart) return notes;
  const code = cart.code;
  const squadName = cart.me?.is_host ? "your squad" : `${cart.host_name}'s squad`;

  if (cart.status === "lobby") {
    const lobby = cart.lobby;
    notes.push({
      id: `lobby:${code}:${cart.members.length}:${lobby.ready_count}`,
      title: `Planning with ${squadName}`,
      detail: `${lobby.ready_count} of ${cart.members.length} ready · to ${cart.delivery_label}`,
      to: "/squad",
      squad: true,
    });
    const plan = lobby.plan;
    if (plan?.options.length > 0) {
      const updated = plan.options.find((o) => o.updated_note)?.updated_note;
      const n = plan.options.length;
      notes.push({
        id: `plan:${code}:${plan.options.map((o) => `${o.restaurant.id}-${o.total}`).join(",")}`,
        title: updated ? "Plan updated" : "Plan ready",
        detail: updated ? `${updated} · ${n} ${n === 1 ? "option" : "options"}` : `${n} ${n === 1 ? "option" : "options"} to choose from`,
        to: "/squad",
        squad: true,
      });
      // "I want this" votes by others (my own vote isn't news to me)
      const wanted = plan.options
        .map((o) => ({ name: o.restaurant.name, others: o.votes.filter((v) => v !== "you") }))
        .filter((o) => o.others.length > 0);
      if (wanted.length > 0) {
        notes.push({
          id: `votes:${code}:${wanted.map((o) => `${o.name}=${o.others.join("+")}`).join(",")}`,
          title: "Squad votes",
          detail: wanted.map((o) => `${o.others.join(", ")} ${o.others.length === 1 ? "wants" : "want"} ${o.name}`).join(" · "),
          to: "/squad",
          squad: true,
        });
      }
    } else if (plan?.message) {
      notes.push({ id: `planmsg:${code}:${plan.message}`, title: "Plan needs a look", detail: plan.message, to: "/squad", squad: true, alert: true });
    }
    return notes;
  }

  const group = cart.members.length > 1;
  if (group && cart.status === "open") {
    notes.push({
      id: `cart:${code}:${cart.restaurant?.id}:${cart.members.length}`,
      title: `Ordering from ${cart.restaurant?.name}`,
      detail: `${squadName[0].toUpperCase()}${squadName.slice(1)} · ${cart.members.length} people · add your dishes`,
      to: "/cart",
      squad: true,
    });
  }
  if (group && cart.status === "locked") {
    const mine = cart.bill?.shares.find((s) => s.is_me);
    if (mine && !mine.is_host && mine.pays > 0 && mine.pay_status === "pending") {
      notes.push({
        id: `pay:${code}:${mine.pays}`,
        title: `Pay ${formatRupees(mine.pays)} to ${cart.host_name}`,
        detail: "The cart is locked. Tap “I've paid” when done.",
        to: "/cart",
        squad: true,
      });
    }
    if (cart.me?.is_host) {
      const waiting = (cart.bill?.shares ?? []).filter((s) => s.pay_status === "marked_paid");
      if (waiting.length > 0) {
        notes.push({
          id: `paid:${code}:${waiting.map((s) => `${s.user_id}-${s.pays}`).join(",")}`,
          title: `${waiting.map((s) => s.name).join(", ")} marked paid`,
          detail: "Tick Received ✓ once the money is in.",
          to: "/cart",
          squad: true,
        });
      }
    }
  }
  if (cart.warning) notes.push({ id: `warn:${code}:${cart.warning}`, title: "Squad deadline", detail: cart.warning, to: "/cart", alert: true });
  if (cart.budget_note) notes.push({ id: `budget:${code}:${cart.budget_note}`, title: "Over your budget", detail: cart.budget_note, to: "/cart", alert: true });
  return notes;
}

function readSeen() {
  try {
    return JSON.parse(localStorage.getItem(SEEN_KEY)) ?? [];
  } catch {
    return [];
  }
}

export function NotificationsProvider({ children }) {
  const { user } = useAuth();
  const { cart, liveOrder, chat } = useCart();
  const { pathname } = useLocation();
  const [seen, setSeen] = useState(readSeen);
  const [chatRead, setChatRead] = useState(readChatRead);

  const chatKey = user && chat ? `${user.id}:${chat.code}` : null;
  const chatUnread = useMemo(() => (chatKey ? unreadMessages(chat, chatRead[chatKey]) : []), [chatKey, chat, chatRead]);

  /** The chat panel is open: everything up to line `id` is read. */
  const markChatRead = useCallback(
    (code, id) => {
      if (!user || !id) return;
      const key = `${user.id}:${code}`;
      setChatRead((prev) => {
        if ((prev[key] ?? 0) >= id) return prev;
        const next = Object.fromEntries([...Object.entries(prev).filter(([k]) => k !== key), [key, id]].slice(-KEEP_CHATS));
        localStorage.setItem(CHAT_READ_KEY, JSON.stringify(next));
        return next;
      });
    },
    [user],
  );

  const notes = useMemo(() => {
    if (!user) return [];
    const note = chatNote(chat, chatUnread);
    return note ? [note, ...buildNotes(cart, liveOrder)] : buildNotes(cart, liveOrder);
  }, [user, cart, liveOrder, chat, chatUnread]);
  const seenSet = useMemo(() => new Set(seen), [seen]);
  const unread = notes.filter((n) => !seenSet.has(n.id));

  const markSeen = useCallback((ids) => {
    setSeen((prev) => {
      const fresh = ids.filter((id) => !prev.includes(id));
      if (fresh.length === 0) return prev;
      const next = [...prev, ...fresh].slice(-KEEP);
      localStorage.setItem(SEEN_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  // Being on the page a note points to counts as reading it.
  const onPage = unread.filter((n) => n.to === pathname).map((n) => n.id).join("|");
  useEffect(() => {
    if (onPage) markSeen(onPage.split("|"));
  }, [onPage, markSeen]);

  const value = {
    notes,
    unreadIds: new Set(unread.map((n) => n.id)),
    unreadCount: unread.length,
    squadUnread: unread.filter((n) => n.squad).length,
    markAllSeen: () => markSeen(notes.map((n) => n.id)),
    chatUnreadCount: chatUnread.length, // for the "Squad chat · 2 new" button
    markChatRead,
  };
  return <NotificationsContext.Provider value={value}>{children}</NotificationsContext.Provider>;
}

export function useNotifications() {
  return useContext(NotificationsContext);
}
