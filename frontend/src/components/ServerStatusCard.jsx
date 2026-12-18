// Phase 1 check: shows whether the frontend can reach the backend (GET /api/health).
export default function ServerStatusCard({ health, error, onRetry }) {
  if (error) {
    return (
      <section className="rounded-2xl border border-red-200 bg-red-50 p-4">
        <h2 className="font-semibold text-red-700">❌ Can't reach the kitchen (backend)</h2>
        <p className="mt-1 text-sm text-red-700">{error}</p>
        <p className="mt-2 text-sm text-stone-600">
          Start it from the <code className="rounded bg-white px-1">backend</code> folder:
        </p>
        <pre className="mt-1 overflow-x-auto rounded-lg bg-white p-2 text-xs">
          .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
        </pre>
        <button
          onClick={onRetry}
          className="mt-3 rounded-full bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
        >
          Try again
        </button>
      </section>
    );
  }

  if (!health) {
    return (
      <section className="animate-pulse rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        <p className="text-sm text-stone-500">Checking the kitchen… 👩‍🍳</p>
      </section>
    );
  }

  const rows = [
    [
      "Data mode",
      { mock: "Mock (fictional restaurants)", live: "Live (Swiggy MCP, read-only)", replay: "Replay (recorded Swiggy data)" }[
        health.data_mode
      ] ?? health.data_mode,
    ],
    ["App time", `${health.server_time} · ${health.server_date}${health.demo_clock ? " (demo clock)" : ""}`],
    ["Restaurants loaded", health.restaurants_available ?? "n/a (counted in mock mode only)"],
    ["Real orders", health.allow_real_orders ? "⚠️ Allowed" : "Off 🔒"],
  ];

  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold text-ok-500">✅ Backend connected</h2>
        <button onClick={onRetry} className="text-sm font-medium text-brand-600 hover:underline">
          Refresh
        </button>
      </div>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-stone-500">{label}</dt>
            <dd className="font-medium text-stone-800">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
