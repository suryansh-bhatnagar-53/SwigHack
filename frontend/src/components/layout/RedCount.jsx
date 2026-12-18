// The small red number on the bell and on "Squad" (unread notifications). Hidden at 0.
export default function RedCount({ count, className = "-top-1.5 -right-2" }) {
  if (!count) return null;
  return (
    <span
      className={`absolute ${className} min-w-[18px] rounded-full bg-red-600 px-1 text-center text-[11px] leading-[18px] font-bold text-white ring-2 ring-white`}
      aria-label={`${count} new`}
    >
      {count > 9 ? "9+" : count}
    </span>
  );
}
