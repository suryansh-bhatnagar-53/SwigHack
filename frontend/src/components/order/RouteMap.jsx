// The delivery route on the tracking screen: 🏪 ——— 🛵 ——— 🏠 (Phase 6).
// `progress` (0..1) comes from the server (services/delivery_sim.py); the browser does no time
// maths. Between two polls (2.5 s) a CSS transition glides the rider to its new spot, so it
// moves smoothly instead of jumping.
const START = 36; // x of the restaurant, in SVG units
const END = 284; // x of the door
const ROAD_Y = 52;

export default function RouteMap({ progress, stage, restaurantEmoji }) {
  const x = START + (END - START) * Math.min(1, Math.max(0, progress));
  const delivered = stage === "delivered";
  const glide = { transition: "transform 2.5s linear" };

  return (
    <svg viewBox="0 0 320 84" className="w-full" role="img" aria-label={`Rider ${Math.round(progress * 100)}% of the way`}>
      {/* The road: dashed grey, then solid orange for the part already ridden */}
      <line x1={START} y1={ROAD_Y} x2={END} y2={ROAD_Y} stroke="#d6d3d1" strokeWidth="4" strokeDasharray="8 7" strokeLinecap="round" />
      <line
        x1={START}
        y1={ROAD_Y}
        x2={END}
        y2={ROAD_Y}
        stroke="var(--color-brand-500)"
        strokeWidth="4"
        strokeLinecap="round"
        style={{ transform: `scaleX(${(x - START) / (END - START)})`, transformOrigin: `${START}px ${ROAD_Y}px`, ...glide }}
      />
      <text x={START} y={ROAD_Y + 8} fontSize="26" textAnchor="middle">
        {restaurantEmoji}
      </text>
      <text x={END} y={ROAD_Y + 8} fontSize="26" textAnchor="middle">
        🏠
      </text>
      {!delivered && (
        // The rider sits above the road; it waits at the restaurant until the food is picked up.
        <g style={{ transform: `translateX(${x}px)`, ...glide }}>
          <text x="0" y={ROAD_Y - 14} fontSize="24" textAnchor="middle">
            🛵
          </text>
        </g>
      )}
      {delivered && (
        <text x={END} y={ROAD_Y - 18} fontSize="18" textAnchor="middle">
          ✅
        </text>
      )}
    </svg>
  );
}
