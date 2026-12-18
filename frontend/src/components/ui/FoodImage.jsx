// A food or place photo that falls back to a soft coloured tile with the emoji when there is no
// photo (Swiggy data, unmatched dishes) or the file fails to load.
import { useState } from "react";

const TILE_COLOURS = ["bg-orange-100", "bg-amber-100", "bg-rose-100", "bg-lime-100", "bg-sky-100", "bg-violet-100"];

// The same id always gets the same colour, so a restaurant's tile doesn't flicker between pages.
function tileColour(seed) {
  const sum = [...String(seed)].reduce((total, ch) => total + ch.charCodeAt(0), 0);
  return TILE_COLOURS[sum % TILE_COLOURS.length];
}

export default function FoodImage({ src, emoji, alt, seed = "x", className = "", emojiSize = "text-6xl" }) {
  const [failedSrc, setFailedSrc] = useState(null);

  if (!src || failedSrc === src) {
    return (
      <div className={`${tileColour(seed)} flex items-center justify-center ${emojiSize} ${className}`} role="img" aria-label={alt}>
        {emoji}
      </div>
    );
  }
  return <img src={src} alt={alt} loading="lazy" onError={() => setFailedSrc(src)} className={`object-cover ${className}`} />;
}
