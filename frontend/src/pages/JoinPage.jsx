// /join/K7QX2M: what an invite link opens. Shows whose squad it is, then joins with MY deadline.
// If I'm already in another cart, the server says so and we ask before discarding/leaving it.
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { apiGet } from "../api/client.js";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { describeNeedBy, useNeedBy } from "../context/NeedByContext.jsx";

export default function JoinPage() {
  const { code } = useParams();
  const { user, checking } = useAuth();
  const { joinSquad, askBeforeSwitching } = useCart();
  const { campus } = useDeliveryLocation();
  const { needBy, openNeedByPicker } = useNeedBy();
  const navigate = useNavigate();
  const [result, setResult] = useState({ code: null, preview: null, error: "" });
  const [busy, setBusy] = useState(false);
  const [joinError, setJoinError] = useState("");

  useEffect(() => {
    if (!user) return;
    let ignore = false;
    apiGet(`/api/carts/${encodeURIComponent(code)}/preview`)
      .then((preview) => !ignore && setResult({ code, preview, error: "" }))
      .catch((err) => !ignore && setResult({ code, preview: null, error: err.message }));
    return () => {
      ignore = true;
    };
  }, [code, user]);

  if (checking) return <SkeletonCards count={1} />;
  if (!user) return <LoginPrompt emoji="👥" text={`Log in to join squad ${code}.`} />;
  if (result.code !== code) return <SkeletonCards count={1} />;
  if (result.error) {
    return (
      <div className="mx-auto max-w-md space-y-3">
        <ErrorBox message={result.error} />
        <Link to="/squad" className="text-sm font-semibold text-brand-600 hover:underline">
          ← Try another code
        </Link>
      </div>
    );
  }

  const p = result.preview;
  const isLobby = p.status === "lobby"; // planning together: no restaurant picked yet (Phase 6.7)

  async function join() {
    setBusy(true);
    setJoinError("");
    try {
      // goes to the cart once joined (straight away, or after "Discard it and join?")
      await askBeforeSwitching(async (replace) => {
        await joinSquad(p.code, replace);
        navigate(isLobby ? "/squad" : "/cart"); // a lobby: fill in my preferences next
      }, `join ${p.host_name}'s squad`);
    } catch (err) {
      setJoinError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-3xl bg-white p-5 text-center shadow-sm ring-1 ring-stone-200 md:mt-6 md:p-6">
      <div className="mx-auto grid h-20 w-20 place-items-center rounded-2xl bg-brand-50 text-5xl" aria-hidden="true">
        {p.restaurant_emoji}
      </div>
      <h1 className="mt-3 text-xl font-extrabold">{p.host_name}'s squad</h1>
      <p className="text-stone-500">
        {isLobby ? "Planning together, no restaurant yet" : p.restaurant_name} · {p.member_count}{" "}
        {p.member_count === 1 ? "person" : "people"} in it
      </p>
      {p.delivery_label && (
        <p className="mt-2 text-sm font-semibold text-stone-700">📍 Delivering to {p.delivery_label}</p>
      )}

      {p.is_member ? (
        <>
          <p className="mt-4 rounded-xl bg-green-50 px-3 py-2 text-sm text-green-800">You're already in this squad.</p>
          <Link
            to={isLobby ? "/squad" : "/cart"}
            className="mt-4 block rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600"
          >
            {isLobby ? "Open the squad" : "Open cart"}
          </Link>
        </>
      ) : p.joinable ? (
        <>
          <div className="mt-4 flex items-center justify-between gap-3 rounded-xl bg-stone-50 px-3 py-2 text-left text-sm">
            <span>
              <span className="block text-xs text-stone-500">My deadline</span>
              <span className="font-semibold">⏰ {describeNeedBy(needBy, campus)}</span>
            </span>
            <button onClick={openNeedByPicker} className="font-semibold text-brand-600 hover:underline">
              Change
            </button>
          </div>
          <p className="mt-2 text-xs text-stone-500">
            The squad orders in time for whoever needs it earliest.
            {isLobby && " After joining, add your budget and cravings."}
          </p>
          {joinError && (
            <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
              {joinError}
            </p>
          )}
          <button
            onClick={join}
            disabled={busy}
            className="mt-4 w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {busy ? "Joining…" : `Join ${p.host_name}'s squad`}
          </button>
        </>
      ) : (
        <p className="mt-4 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">{p.reason}</p>
      )}
    </div>
  );
}
