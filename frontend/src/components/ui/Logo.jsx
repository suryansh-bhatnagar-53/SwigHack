// SquadSync logo: our own mark, three "squad" dots over a shared bowl, on a warm orange tile.
// (Deliberately not Swiggy's logo, shape or colour.) public/favicon.svg is the same drawing.
import { useId } from "react";

export function LogoMark({ size = 40 }) {
  // A unique gradient id per logo: with a shared id, the phone logo would point at the gradient
  // inside the hidden desktop sidebar, and gradients inside hidden elements don't paint.
  const gradientId = useId();
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true" className="shrink-0">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f97316" />
          <stop offset="1" stopColor="#e8590c" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="11" fill={`url(#${gradientId})`} />
      {/* three friends */}
      <circle cx="13" cy="12.5" r="3" fill="#fff" />
      <circle cx="20" cy="10" r="3" fill="#fff" />
      <circle cx="27" cy="12.5" r="3" fill="#fff" />
      {/* the shared bowl */}
      <path d="M8.5 19h23a11.5 11.5 0 0 1-23 0z" fill="#fff" />
      <path d="M14 31.5h12" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}

export default function Logo({ compact = false, size = 40 }) {
  return (
    <span className="flex items-center gap-2.5 text-xl font-extrabold tracking-tight">
      <LogoMark size={size} />
      {!compact && (
        <span className="text-stone-900">
          Squad<span className="text-brand-500">Sync</span>
        </span>
      )}
    </span>
  );
}
