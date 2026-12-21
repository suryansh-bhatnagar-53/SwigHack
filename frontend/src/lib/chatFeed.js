// Squad chat helpers (21 Dec). Pure functions, no imports, so tests/test_squad_chat.py can run them
// with Node, like lib/photoPick.js.
//
// The cart poll (CartContext, every 2.5 s) asks /api/carts/mine?chat=CODE&after=ID and gets the
// chat's NEW lines only. `fresh: true` means "the newest lines of this squad: replace what you had"
// (first poll, or I moved to another squad).

/** The newest line's id I have (0 = none): the poll's `after`. */
export function lastChatId(chat) {
  const messages = chat?.messages ?? [];
  return messages.length ? messages[messages.length - 1].id : 0;
}

/** Add a poll's answer to the chat I have. Two polls may bring the same lines: ids decide. */
export function mergeChat(current, incoming) {
  if (!incoming) return null; // no squad chat any more
  if (incoming.fresh || !current || current.code !== incoming.code) return incoming;
  const last = lastChatId(current);
  const newer = incoming.messages.filter((m) => m.id > last);
  return { ...incoming, messages: newer.length ? [...current.messages, ...newer] : current.messages };
}

/** Unread = lines other people WROTE (typed or quick) after the last one I read. The app's own lines
 * ("Riya joined") don't count: the bell already has notes for those. */
export function unreadMessages(chat, readId) {
  return (chat?.messages ?? []).filter((m) => m.kind !== "event" && !m.is_mine && m.id > (readId ?? 0));
}
