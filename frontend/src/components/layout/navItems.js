// The main sections (Apka AI added for C3). Shared by the desktop sidebar and the mobile bottom nav,
// so both always show the same links.
import { CartIcon, HomeIcon, OrdersIcon, SparkIcon, SquadIcon } from "../ui/Icons.jsx";

export const NAV_ITEMS = [
  { to: "/", label: "Home", Icon: HomeIcon },
  { to: "/squad", label: "Squad", Icon: SquadIcon },
  { to: "/cart", label: "Cart", Icon: CartIcon },
  { to: "/orders", label: "Orders", Icon: OrdersIcon },
  { to: "/ai", label: "Apka AI", Icon: SparkIcon },
];
