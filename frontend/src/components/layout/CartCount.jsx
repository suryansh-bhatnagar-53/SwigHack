// The little orange number on the Cart icon (sidebar and bottom nav).
import { useCart } from "../../context/CartContext.jsx";

export default function CartCount() {
  const { cart } = useCart();
  if (!cart?.item_count) return null;
  return (
    <span className="absolute -top-1.5 -right-2 min-w-[18px] rounded-full bg-brand-500 px-1 text-center text-[11px] leading-[18px] font-bold text-white">
      {cart.item_count}
    </span>
  );
}
