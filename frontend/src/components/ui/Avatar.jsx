// A round initial ("R" for Riya) standing in for a profile photo.
export default function Avatar({ name, className = "h-9 w-9 text-sm" }) {
  return (
    <span
      className={`grid shrink-0 place-items-center rounded-full bg-brand-100 font-bold text-brand-700 ${className}`}
      aria-hidden="true"
    >
      {name.slice(0, 1).toUpperCase()}
    </span>
  );
}
