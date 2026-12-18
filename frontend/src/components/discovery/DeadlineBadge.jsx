// "Will it arrive in time?" pill: a coloured status dot + the backend's words.
// The backend decides the badge (ok / tight / late) and its text; we only pick the colours.
// Darker text shades than our *-500 tokens, so small text stays readable on the pale fills.
const STYLES = {
  ok: { pill: "bg-green-50 text-green-800 ring-green-200", dot: "bg-green-600" },
  tight: { pill: "bg-amber-50 text-amber-800 ring-amber-200", dot: "bg-amber-500" },
  late: { pill: "bg-red-50 text-red-700 ring-red-200", dot: "bg-red-600" },
};

export default function DeadlineBadge({ badge, label, className = "" }) {
  if (!badge) return null;
  const style = STYLES[badge];
  return (
    <p
      className={`inline-flex max-w-full items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${style.pill} ${className}`}
    >
      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${style.dot}`} aria-hidden="true" />
      <span className="truncate">{label}</span>
    </p>
  );
}

/** The same coloured dot on its own, for counts and small status lines. */
export function StatusDot({ badge, className = "" }) {
  return <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${STYLES[badge].dot} ${className}`} aria-hidden="true" />;
}
