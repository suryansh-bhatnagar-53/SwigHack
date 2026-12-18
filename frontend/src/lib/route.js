// Drawing helpers for the tracking map: where along the route a progress of 0..1 is.
// Pure geometry for DRAWING only: the server decides the progress (one-clock rule).
// Distances use a flat-earth approximation, which is plenty for a few kilometres.

const RAD = Math.PI / 180;

function metresBetween([lat1, lng1], [lat2, lng2]) {
  const x = (lng2 - lng1) * RAD * Math.cos(((lat1 + lat2) / 2) * RAD);
  const y = (lat2 - lat1) * RAD;
  return Math.hypot(x, y) * 6371000;
}

/** Bearing from a to b in degrees, 0 = north, 90 = east. */
function bearing([lat1, lng1], [lat2, lng2]) {
  const x = (lng2 - lng1) * Math.cos(((lat1 + lat2) / 2) * RAD);
  const y = lat2 - lat1;
  return (Math.atan2(x, y) / RAD + 360) % 360;
}

/** Cumulative metres at each point: [0, d1, d1+d2, ...]. Work it out once per route. */
export function measure(points) {
  const along = [0];
  for (let i = 1; i < points.length; i++) along.push(along[i - 1] + metresBetween(points[i - 1], points[i]));
  return along;
}

/** The point at `progress` (0..1 of the distance), its heading, and the route split there:
 *  {point: [lat, lng], heading, done: [...points travelled], left: [...points still to go]}. */
export function pointAt(points, along, progress) {
  const total = along[along.length - 1];
  const p = Math.min(1, Math.max(0, progress));
  if (points.length < 2 || total === 0) {
    return { point: points[0], heading: 90, done: [points[0]], left: points };
  }
  const target = p * total;
  let i = 1;
  while (i < along.length - 1 && along[i] < target) i++;
  const a = points[i - 1];
  const b = points[i];
  const segment = along[i] - along[i - 1];
  const t = segment === 0 ? 0 : (target - along[i - 1]) / segment;
  const point = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  return {
    point,
    heading: bearing(a, b),
    done: [...points.slice(0, i), point],
    left: [point, ...points.slice(i)],
  };
}
