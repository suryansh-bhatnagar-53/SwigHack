// My current cart (solo or squad), shared by every page, the nav badge and the sidebar.
//
// Live updates = polling: GET /api/carts/mine every 2.5 s while logged in. So when Arjun adds
// a dish, Riya's window shows it within 2.5 s. Every cart action also answers with the fresh
// cart, which we show straight away (no waiting for the next poll).
//
// All rules (who may lock, edit, leave...) are checked by the backend. The cart view says what
// I'm allowed to do (cart.me.can_lock, ...), and pages only use that to show or hide buttons.
//
// Squad chat (21 Dec) rides on the same poll: it sends ?chat=CODE&after=ID (the chat I have and its
// newest line) and gets only newer lines back (lib/chatFeed.js merges them). No extra requests.
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { apiDelete, apiGet, apiPatch, apiPost } from "../api/client.js";
import { lastChatId, mergeChat } from "../lib/chatFeed.js";
import { useAuth } from "./AuthContext.jsx";
import { useDeliveryLocation } from "./LocationContext.jsx";
import { needByBody, useNeedBy } from "./NeedByContext.jsx";

export const POLL_MS = 2500;
const CartContext = createContext(null);

export function CartProvider({ children }) {
  const { user } = useAuth();
  const { location } = useDeliveryLocation();
  const { needBy } = useNeedBy();
  // Whose cart it is, so a different login never sees the previous person's cart for a moment.
  // liveOrder (Phase 6): my squad's order that is still on its way ({id, stage_label, minutes_left...}).
  // chat: my squad's chat ({code, messages, can_post...}), or null (no squad, a solo cart).
  const [state, setState] = useState({ userId: null, cart: null, liveOrder: null, chat: null });
  const [pollError, setPollError] = useState("");
  // The "You already have a cart... Discard it?" question, when one is open (see askBeforeSwitching).
  const [switchQuestion, setSwitchQuestion] = useState(null);
  // Counts finished actions. A poll that started BEFORE an action may answer AFTER it with
  // older data; comparing counts lets us drop that stale answer.
  const actionCount = useRef(0);

  const userId = user?.id ?? null;
  const loaded = userId !== null && state.userId === userId;
  const cart = loaded ? state.cart : null;
  const liveOrder = loaded ? state.liveOrder : null;
  const chat = loaded ? state.chat : null;
  // The chat the next poll asks about (a ref: the poll timer must not restart on every new line).
  const chatRef = useRef(null);
  useEffect(() => {
    chatRef.current = chat;
  }, [chat]);

  const refreshCart = useCallback(async () => {
    if (userId === null) return;
    const before = actionCount.current;
    const have = chatRef.current;
    const query = have ? `?chat=${encodeURIComponent(have.code)}&after=${lastChatId(have)}` : "";
    try {
      const mine = await apiGet(`/api/carts/mine${query}`);
      if (actionCount.current === before) {
        setState((prev) => ({
          userId,
          cart: mine.cart,
          liveOrder: mine.live_order,
          chat: mergeChat(prev.userId === userId ? prev.chat : null, mine.chat),
        }));
      }
      setPollError("");
    } catch (err) {
      setPollError(err.message); // keep showing the last cart; the next poll may work
    }
  }, [userId]);

  useEffect(() => {
    if (userId === null) return;
    refreshCart();
    const timer = setInterval(refreshCart, POLL_MS);
    return () => clearInterval(timer);
  }, [userId, refreshCart]);

  /** Send a cart request. Its answer is the fresh cart view ({code, ...}) or e.g. {left: true}. */
  const cartRequest = useCallback(
    async (send) => {
      const result = await send();
      actionCount.current += 1;
      if (result?.code) {
        setState((prev) => {
          const same = prev.userId === userId;
          return { userId, cart: result, liveOrder: same ? prev.liveOrder : null, chat: same ? prev.chat : null };
        });
      }
      else await refreshCart(); // e.g. {left: true}, or a placed order: ask for the fresh state
      return result;
    },
    [userId, refreshCart],
  );

  // --- Starting, joining, adding (these may hit "you already have a cart") ---------

  const startCart = useCallback(
    (restaurant, mode, replaceCurrent = false) =>
      cartRequest(() =>
        apiPost("/api/carts", {
          restaurant_id: restaurant.id,
          mode,
          delivery_label: location.label.slice(0, 80),
          delivery_spot_id: location.spotId ?? null,
          delivery_lat: location.lat,
          delivery_lng: location.lng,
          ...needByBody(needBy), // my deadline
          replace_current: replaceCurrent,
        }),
      ),
    [cartRequest, location, needBy],
  );

  /** "Plan with squad" (Phase 6.7): a squad with no restaurant yet. MY delivery spot becomes
   * everyone's, and my "need by" choice is my deadline. */
  const startLobby = useCallback(
    // choice: a deadline for this squad only (Apka AI passes the time from the chat); default = my need-by
    (replaceCurrent = false, choice = null) =>
      cartRequest(() =>
        apiPost("/api/carts/lobby", {
          delivery_label: location.label.slice(0, 80),
          delivery_spot_id: location.spotId ?? null,
          delivery_lat: location.lat,
          delivery_lng: location.lng,
          ...needByBody(choice ?? needBy),
          replace_current: replaceCurrent,
        }),
      ),
    [cartRequest, location, needBy],
  );

  const joinSquad = useCallback(
    (code, replaceCurrent = false) =>
      cartRequest(() =>
        apiPost(`/api/carts/${encodeURIComponent(code)}/join`, { ...needByBody(needBy), replace_current: replaceCurrent }),
      ),
    [cartRequest, needBy],
  );

  /** ADD on a menu: into my cart if it's from this restaurant, else start a solo cart first. */
  const addDish = useCallback(
    async (restaurant, menuItemId, replaceCurrent = false) => {
      let code = cart?.restaurant?.id === restaurant.id ? cart.code : null; // a lobby has no restaurant yet
      if (!code) code = (await startCart(restaurant, "solo", replaceCurrent)).code;
      return cartRequest(() => apiPost(`/api/carts/${code}/items`, { menu_item_id: menuItemId, quantity: 1 }));
    },
    [cart, startCart, cartRequest],
  );

  /**
   * Run `action(replaceCurrent)`. If the server says I'm already in another cart, ask first
   * ("Discard it and join Riya's squad?"); on "yes" the action runs again with replaceCurrent=true.
   * `goal` finishes the question, e.g. "join Riya's squad". Other errors are thrown as usual.
   */
  const askBeforeSwitching = useCallback(async (action, goal) => {
    try {
      return await action(false);
    } catch (err) {
      if (err.code !== "already_in_cart") throw err;
      setSwitchQuestion({ current: err.data.current, goal, retry: () => action(true) });
      return null;
    }
  }, []);

  // --- Changing my cart (cart.code is the current cart) --------------------------

  /** Squad chat: post {kind: "text", text} or {kind: "quick", quick}, then poll at once so it shows. */
  const sendChat = useCallback(
    async (code, message) => {
      await apiPost(`/api/carts/${encodeURIComponent(code)}/messages`, message);
      await refreshCart();
    },
    [refreshCart],
  );

  const value = {
    cart,
    liveOrder,
    chat,
    sendChat,
    loaded,
    pollError,
    refreshCart,
    startCart,
    startLobby,
    joinSquad,
    addDish,
    askBeforeSwitching,
    switchQuestion,
    closeSwitchQuestion: () => setSwitchQuestion(null),
    setQuantity: (item, quantity) =>
      cartRequest(() => apiPatch(`/api/carts/${cart.code}/items/${item.id}`, { quantity })),
    removeItem: (item) => cartRequest(() => apiDelete(`/api/carts/${cart.code}/items/${item.id}`)),
    setSharing: (item, isShared, sharedWith) =>
      cartRequest(() =>
        apiPatch(`/api/carts/${cart.code}/items/${item.id}`, isShared ? { is_shared: true, shared_with: sharedWith } : { is_shared: false }),
      ),
    updateMyDeadline: (choice) => cartRequest(() => apiPatch(`/api/carts/${cart.code}/me`, needByBody(choice))),
    lock: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/lock`)),
    unlock: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/unlock`)),
    leave: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/leave`)),
    cancel: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/cancel`)),
    // Manual pay (Phase 5): the money itself moves outside the app; these only record it.
    markPaid: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/paid`)),
    markReceived: (userId, received) =>
      cartRequest(() => apiPost(`/api/carts/${cart.code}/members/${userId}/received`, { received })),
    // Squad lobby (Phase 6.7). The AI only suggests; "Use this" fills the cart, and the usual
    // lock -> bill -> pay flow follows.
    // Host: the squad's delivery spot ({label, lat, lng, spotId}), lobby or open cart.
    setSquadDelivery: (place) =>
      cartRequest(() =>
        apiPatch(`/api/carts/${cart.code}/delivery`, {
          delivery_label: place.label,
          delivery_spot_id: place.spotId ?? null,
          delivery_lat: place.lat,
          delivery_lng: place.lng,
        }),
      ),
    savePrefs: (prefs) => cartRequest(() => apiPatch(`/api/carts/${cart.code}/prefs`, prefs)),
    // C2: host, lobby -> an open squad cart at this restaurant ("Pick food ourselves").
    chooseRestaurant: (restaurantId) =>
      cartRequest(() => apiPost(`/api/carts/${cart.code}/restaurant`, { restaurant_id: restaurantId })),
    planOrder: () => cartRequest(() => apiPost(`/api/carts/${cart.code}/plan`)),
    // "I want this" on a plan option (any member; option null = take my vote back)
    votePlan: (option) => cartRequest(() => apiPost(`/api/carts/${cart.code}/plan/vote`, { option })),
    choosePlan: (option) => cartRequest(() => apiPost(`/api/carts/${cart.code}/plan/use`, { option })),
    // Phase 6: ONLY the final confirm screen (/cart/confirm) calls this. The order is simulated
    // in our database (never sent to Swiggy); the answer is the order's tracking view ({id, ...}).
    placeOrder: (placeAnyway) =>
      cartRequest(() => apiPost(`/api/carts/${cart.code}/order`, { host_confirmed: true, place_anyway: placeAnyway })),
  };
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  return useContext(CartContext);
}

/**
 * Phase 6: when the squad on this page gets ordered by the host, go to its tracking page.
 * (An ordered cart is no longer "my cart", so the poll answers cart: null plus live_order;
 * live_order.cart_code tells us it is the same squad, not an older order.)
 */
export function useFollowOrder() {
  const { cart, liveOrder } = useCart();
  const navigate = useNavigate();
  const lastCode = useRef(null);
  useEffect(() => {
    if (cart) lastCode.current = cart.code;
    else if (liveOrder && liveOrder.cart_code === lastCode.current) navigate(`/orders/${liveOrder.id}`, { replace: true });
  }, [cart, liveOrder, navigate]);
}

/**
 * Where the food goes (19 Dec). While I'm in a squad (a lobby or a group cart), the SQUAD's spot: the
 * order arrives once, at the spot the host set. Otherwise my own delivery location. The top bar's
 * "Delivering to" shows it and the home, category and menu pages race it, so the label, distances and
 * badges always agree. squad = my squad's cart (null when it is my own location).
 */
export function useDeliveryTarget() {
  const { cart } = useCart();
  const { location } = useDeliveryLocation();
  if (cart?.mode !== "group" || cart.delivery_lat == null || cart.delivery_lng == null) {
    return { location, squad: null };
  }
  const squadSpot = {
    label: cart.delivery_label,
    lat: cart.delivery_lat,
    lng: cart.delivery_lng,
    spotId: cart.delivery_spot_id ?? null,
    source: cart.delivery_spot_id ? "spot" : "map",
    note: "",
  };
  return { location: squadSpot, squad: cart };
}

/** The page where my squad's delivery spot is shown and the host changes it. */
export const squadSpotPage = (cart) => (cart.status === "lobby" ? "/squad" : "/cart");

/**
 * For the home and menu requests: "&squad=CODE" while I'm in a squad of 2+, so their badges race
 * the SQUAD's earliest deadline (the backend checks I'm really in it). Plus a key that changes
 * when that deadline changes (someone joins, leaves or picks an earlier time), to refetch then.
 */
export function useSquadQuery() {
  const { cart } = useCart();
  if (!cart || cart.members.length < 2) return { squadQuery: "", squadKey: "" };
  const owner = cart.group_deadline;
  return {
    squadQuery: `&squad=${encodeURIComponent(cart.code)}`,
    squadKey: owner ? `${owner.user_id}|${owner.deadline.due_label}` : "none",
  };
}
