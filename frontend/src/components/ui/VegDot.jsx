// The standard Indian food label: green square with a dot = veg,
// red square with a triangle = non-veg.
export default function VegDot({ isVeg, className = "" }) {
  if (isVeg) {
    return (
      <span
        className={`inline-grid h-4 w-4 shrink-0 place-items-center rounded-sm border-2 border-ok-500 ${className}`}
        role="img"
        aria-label="Veg"
        title="Veg"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-ok-500" />
      </span>
    );
  }
  return (
    <span
      className={`inline-grid h-4 w-4 shrink-0 place-items-center rounded-sm border-2 border-late-500 ${className}`}
      role="img"
      aria-label="Non-veg"
      title="Non-veg"
    >
      {/* A CSS triangle: only the bottom border is coloured */}
      <span className="h-0 w-0 border-x-4 border-b-[7px] border-x-transparent border-b-late-500" />
    </span>
  );
}
