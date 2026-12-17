// 🟢 / 🟠 / 🔴 "will it arrive in time?" pill. The backend decides the badge and its words.
// Darker text shades than our *-500 tokens, so small text stays readable on the pale fills.
const STYLES = {
  ok: "bg-green-50 text-green-800 ring-green-200",
  tight: "bg-amber-50 text-amber-800 ring-amber-200",
  late: "bg-red-50 text-red-700 ring-red-200",
};

export default function DeadlineBadge({ badge, label, className = "" }) {
  if (!badge) return null;
  return (
    <p className={`inline-block rounded-lg px-2 py-0.5 text-xs font-semibold ring-1 ${STYLES[badge]} ${className}`}>
      {label}
    </p>
  );
}
