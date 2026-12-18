// C2, "Pick food ourselves": while my squad is still a lobby, the home and menu pages say so.
// On a menu page the HOST gets "Choose <restaurant> for the squad"; that turns the lobby into a
// normal squad cart where everyone adds their own dishes (with private budget warnings).
import { useState } from "react";
import { useNavigate } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { SquadIcon } from "../ui/Icons.jsx";

export default function PickOwnBanner({ restaurant = null, className = "" }) {
  const { cart, chooseRestaurant } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (cart?.status !== "lobby") return null;
  const isHost = cart.me.is_host;

  async function choose() {
    setBusy(true);
    setError("");
    try {
      await chooseRestaurant(restaurant.id);
      navigate("/cart");
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  let text;
  if (!isHost) text = `${cart.host_name} is choosing the restaurant for your squad. You'll add your own dishes once it's picked.`;
  else if (restaurant) text = `Picking food yourselves? Choose ${restaurant.name} and everyone adds their own dishes.`;
  else text = "Picking food yourselves: open a restaurant, then tap “Choose for the squad”.";

  return (
    <div className={`rounded-2xl bg-brand-50 px-4 py-3 ring-1 ring-brand-100 ${className}`}>
      <div className="flex flex-wrap items-center gap-3">
        <SquadIcon className="h-5 w-5 shrink-0 text-brand-600" />
        <p className="min-w-0 flex-1 text-sm text-stone-700">{text}</p>
        {isHost && restaurant && (
          <button
            onClick={choose}
            disabled={busy}
            className="shrink-0 rounded-lg bg-brand-500 px-3 py-1.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy ? "Choosing…" : "Choose for the squad"}
          </button>
        )}
        {!restaurant && (
          <button onClick={() => navigate("/squad")} className="shrink-0 text-sm font-semibold text-brand-600 hover:underline">
            Back to the squad
          </button>
        )}
      </div>
      {error && (
        <p className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
