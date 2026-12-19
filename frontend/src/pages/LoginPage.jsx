// Log in with a phone number + OTP (mock: no SMS, the OTP is shown on screen), or with one tap
// as a fictional demo user. /login?next=/cart sends you back where you were.
import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { apiGet, apiPost } from "../api/client.js";
import UpiField from "../components/cart/UpiField.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { spotToLocation, useDeliveryLocation } from "../context/LocationContext.jsx";
import { useNeedBy } from "../context/NeedByContext.jsx";
import { askWhileStarting } from "../lib/whileStarting.js";

/** Only go back to a page of OUR app ("/cart"), never to another website ("//evil.com"). */
function safeNext(next) {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

export default function LoginPage() {
  const { user, checking, finishLogin, logOut } = useAuth();
  const { campus, setLocation } = useDeliveryLocation();
  const { setNeedBy } = useNeedBy();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();

  const [demoUsers, setDemoUsers] = useState([]);
  const [step, setStep] = useState("phone"); // "phone" -> "otp"
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [hint, setHint] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Empty when the backend has demo logins off, so the demo buttons simply don't appear.
  // If this page loaded before the backend was up, ask again every 2 s for up to 30 s (whileStarting.js).
  useEffect(() => askWhileStarting(() => apiGet("/api/auth/demo-users"), setDemoUsers), []);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const sendOtp = (event) => {
    event.preventDefault();
    run(async () => {
      const result = await apiPost("/api/auth/request-otp", { name, phone });
      setHint(result.hint);
      setStep("otp");
    });
  };

  const verifyOtp = (event) => {
    event.preventDefault();
    run(async () => {
      finishLogin(await apiPost("/api/auth/verify-otp", { name, phone, otp }));
      navigate(next, { replace: true });
    });
  };

  // A demo user also gets their hostel as the delivery spot and its gate as their deadline,
  // so the three demo windows start with three different deadlines.
  const demoLogin = (demo) =>
    run(async () => {
      finishLogin(await apiPost("/api/auth/demo-login", { key: demo.key }));
      const spot = campus?.spots.find((s) => s.id === demo.hostel_spot_id);
      if (spot) {
        setLocation(spotToLocation(spot));
        if (spot.gate_closes) setNeedBy({ kind: "gate", spotId: spot.id });
      }
      navigate(next, { replace: true });
    });

  if (checking) return <SkeletonCards count={1} />;

  if (user) {
    return (
      <Card title={`👋 Hi, ${user.name}`}>
        <p className="text-sm text-stone-500">You're logged in on this browser.</p>
        <div className="mt-4">
          <UpiField hint="When you host a squad, your friends pay you their share here (from their own UPI app)." />
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link to={next} className="rounded-xl bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600">
            Continue
          </Link>
          <button
            onClick={logOut}
            className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50"
          >
            Log out
          </button>
        </div>
      </Card>
    );
  }

  return (
    <Card title="Log in to order">
      <p className="text-sm text-stone-500">You need an account to add to a cart or join a squad.</p>

      {step === "phone" ? (
        <form onSubmit={sendOtp} className="mt-4 space-y-3">
          <Field label="Your name" id="login-name">
            <input
              id="login-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={40}
              autoComplete="given-name"
              className={INPUT}
            />
          </Field>
          <Field label="Mobile number" id="login-phone">
            <input
              id="login-phone"
              type="tel"
              inputMode="numeric"
              value={phone}
              onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
              required
              maxLength={10}
              placeholder="10 digits"
              autoComplete="tel-national"
              className={INPUT}
            />
          </Field>
          <SubmitButton busy={busy}>Send OTP</SubmitButton>
        </form>
      ) : (
        <form onSubmit={verifyOtp} className="mt-4 space-y-3">
          <p className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">{hint}</p>
          <Field label={`OTP sent to ${phone}`} id="login-otp">
            <input
              id="login-otp"
              inputMode="numeric"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
              required
              maxLength={6}
              autoComplete="one-time-code"
              className={`${INPUT} tracking-[0.4em]`}
            />
          </Field>
          <SubmitButton busy={busy}>Verify & log in</SubmitButton>
          <button type="button" onClick={() => setStep("phone")} className="text-sm font-semibold text-brand-600 hover:underline">
            ← Change number
          </button>
        </form>
      )}

      {error && (
        <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}

      {demoUsers.length > 0 && (
        <div className="mt-6 border-t border-stone-200 pt-4">
          <h2 className="text-xs font-bold uppercase tracking-wide text-stone-500">Demo users (fictional)</h2>
          <p className="mt-1 text-xs text-stone-500">One per browser window, to show a squad ordering together.</p>
          <div className="mt-3 grid gap-2">
            {demoUsers.map((demo) => (
              <button
                key={demo.key}
                onClick={() => demoLogin(demo)}
                disabled={busy}
                className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-left ring-1 ring-stone-200 hover:bg-brand-50 disabled:opacity-50"
              >
                <Avatar name={demo.name} />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">Log in as {demo.name}</span>
                  <span className="block truncate text-xs text-stone-500">{demo.hostel_label}</span>
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}

const INPUT =
  "w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none";

function Card({ title, children }) {
  return (
    <div className="mx-auto max-w-md rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200 md:mt-6 md:p-6">
      <h1 className="text-xl font-extrabold">{title}</h1>
      {children}
    </div>
  );
}

function Field({ label, id, children }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-semibold text-stone-700">
        {label}
      </label>
      {children}
    </div>
  );
}

function SubmitButton({ busy, children }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="w-full rounded-xl bg-brand-500 py-2.5 font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
    >
      {busy ? "Please wait…" : children}
    </button>
  );
}
