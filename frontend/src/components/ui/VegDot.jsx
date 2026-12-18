// The official Indian (FSSAI) food marks, drawn as SVG:
//   Veg     = green square outline with a filled green circle
//   Non-veg = brown square outline with a filled brown triangle (FSSAI symbol since 2022)
// Public labelling symbols, not any company's logo.
const GREEN = "#008a00";
const BROWN = "#7b3f00";

export default function VegDot({ isVeg, size = 16, className = "" }) {
  const colour = isVeg ? GREEN : BROWN;
  const label = isVeg ? "Veg" : "Non-veg";
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      role="img"
      aria-label={label}
      className={`inline-block shrink-0 ${className}`}
    >
      <title>{label}</title>
      <rect x="0.75" y="0.75" width="14.5" height="14.5" rx="1.5" fill="#fff" stroke={colour} strokeWidth="1.5" />
      {isVeg ? <circle cx="8" cy="8" r="3.75" fill={colour} /> : <path d="M8 3.6 L12.4 11.6 H3.6 Z" fill={colour} />}
    </svg>
  );
}
