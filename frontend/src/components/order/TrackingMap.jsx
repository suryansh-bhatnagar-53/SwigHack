// The tracking map: OpenStreetMap tiles (Leaflet, like MapPicker), the road route frozen on the order,
// the restaurant (mock only), the delivery pin, and a SIMULATED rider at the server's rider_progress.
//
// Built once: polls only move the rider and re-split the line (travelled part muted, the rest brand
// orange), straight through Leaflet, so React never re-creates the map. Between polls the rider glides
// with requestAnimationFrame (a drawing effect only: where it should be comes from the server);
// prefers-reduced-motion jumps instead. Swiggy orders have no restaurant point: the delivery pin only.
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useMemo, useRef } from "react";
import { MapContainer, Marker, TileLayer, Tooltip, useMap } from "react-leaflet";
import { POLL_MS } from "../../context/CartContext.jsx";
import { measure, pointAt } from "../../lib/route.js";

const BRAND = "#e8590c"; // brand-500
const DONE = "#a8a29e"; // stone-400: the part already ridden

// Our scooter (the same drawing as ScooterIcon in Icons.jsx), facing east, in a white disc.
const SCOOTER_SVG =
  '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" ' +
  'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="17" r="2.5"/>' +
  '<circle cx="18" cy="17" r="2.5"/><path d="M8.5 17h7l-2-8h3"/><path d="M4 12h5l2 5"/></svg>';

const RIDER_ICON = L.divIcon({
  html:
    '<div style="width:40px;height:40px;border-radius:9999px;background:#fff;border:3px solid ' + BRAND +
    ';box-shadow:0 2px 6px rgba(0,0,0,.3);display:grid;place-items:center;color:' + BRAND + '">' +
    '<div data-rider-rotate style="display:grid;place-items:center;transition:transform .3s">' + SCOOTER_SVG + "</div></div>",
  className: "",
  iconSize: [40, 40],
  iconAnchor: [20, 20],
});

function placeIcon(emoji) {
  return L.divIcon({
    html:
      '<div style="width:38px;height:38px;border-radius:12px;background:#fff;border:2px solid #d6d3d1;' +
      'box-shadow:0 2px 6px rgba(0,0,0,.25);display:grid;place-items:center;font-size:22px">' + emoji + "</div>",
    className: "",
    iconSize: [38, 38],
    iconAnchor: [19, 19],
  });
}

// Our own drop pin (brand orange), the tip on the delivery point.
const PIN_ICON = L.divIcon({
  html:
    '<svg viewBox="0 0 24 24" width="36" height="36" aria-hidden="true" style="filter:drop-shadow(0 2px 2px rgba(0,0,0,.35))">' +
    '<path d="M12 22s7-6.2 7-12a7 7 0 10-14 0c0 5.8 7 12 7 12z" fill="' + BRAND + '" stroke="#fff" stroke-width="1.5"/>' +
    '<circle cx="12" cy="10" r="2.6" fill="#fff"/></svg>',
  className: "",
  iconSize: [36, 36],
  iconAnchor: [18, 34],
});

function prefersReducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}

/** Turn the scooter to the direction of travel, keeping its wheels down when it rides west. */
function turnRider(marker, heading) {
  const inner = marker.getElement()?.querySelector("[data-rider-rotate]");
  if (!inner) return;
  const angle = heading - 90; // the drawing faces east (90°)
  inner.style.transform = angle > 90 || angle < -90 ? `rotate(${angle}deg) scaleY(-1)` : `rotate(${angle}deg)`;
}

/** The route, the rider and the camera. Everything is created once per route. */
function RiderLayer({ route, progress, follow, sizeKey }) {
  const map = useMap();
  const along = useMemo(() => measure(route), [route]);
  const layers = useRef(null);
  const shown = useRef(progress); // the progress drawn right now (glides toward the server's)
  const followRef = useRef(follow);
  useEffect(() => {
    followRef.current = follow;
  }, [follow]);

  // Create the lines + rider once, and fit the whole route in view.
  useEffect(() => {
    const done = L.polyline([], { color: DONE, weight: 6, opacity: 0.9, lineCap: "round" }).addTo(map);
    const left = L.polyline([], { color: BRAND, weight: 6, opacity: 0.95, lineCap: "round" }).addTo(map);
    const rider = L.marker(route[0], { icon: RIDER_ICON, keyboard: false, zIndexOffset: 1000, title: "Simulated rider" }).addTo(map);
    layers.current = { done, left, rider };
    // Fit the whole route, after the map has its final size (it loads lazily, and the phone sheet
    // sets its height): measure, then fit.
    const fit = () => {
      map.invalidateSize();
      map.fitBounds(L.latLngBounds(route), { padding: [56, 56] });
    };
    fit();
    const timer = setTimeout(fit, 350);
    return () => {
      clearTimeout(timer);
      done.remove();
      left.remove();
      rider.remove();
      layers.current = null;
    };
  }, [map, route]);

  // Draw at a progress: rider position + heading, and the line split there.
  const draw = useMemo(
    () => (p) => {
      const l = layers.current;
      if (!l) return;
      const at = pointAt(route, along, p);
      l.rider.setLatLng(at.point);
      l.done.setLatLngs(at.done);
      l.left.setLatLngs(at.left);
      if (p > 0 && p < 1) turnRider(l.rider, at.heading);
      if (followRef.current) map.panTo(at.point, { animate: false });
    },
    [route, along, map],
  );

  // Each poll: glide from what's drawn to the server's progress over one poll interval.
  useEffect(() => {
    const from = shown.current;
    const to = progress;
    if (prefersReducedMotion() || to < from || to - from > 0.5) {
      shown.current = to; // jump (also after a long gap, or if the server went back)
      draw(to);
      return;
    }
    let frame;
    const started = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - started) / POLL_MS);
      shown.current = from + (to - from) * k;
      draw(shown.current);
      if (k < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [progress, draw]);

  // The map changed size (phone sheet moved, window resized): show the whole route again,
  // unless we're following the rider.
  const firstSize = useRef(true);
  useEffect(() => {
    if (firstSize.current) {
      firstSize.current = false; // the create effect above already fitted it
      return;
    }
    const timer = setTimeout(() => {
      map.invalidateSize();
      if (followRef.current && layers.current) map.panTo(layers.current.rider.getLatLng(), { animate: false });
      else map.fitBounds(L.latLngBounds(route), { padding: [56, 56] });
    }, 330); // after the height transition (300 ms)
    return () => clearTimeout(timer);
  }, [sizeKey, map, route]);

  // Turning "Follow rider" on centres it at once.
  useEffect(() => {
    if (follow && layers.current) map.panTo(layers.current.rider.getLatLng());
  }, [follow, map]);

  return null;
}

// Leaflet measures its box once; the phone sheet changes the map's height: measure again.
function KeepSize({ sizeKey }) {
  const map = useMap();
  useEffect(() => {
    const timer = setTimeout(() => map.invalidateSize(), 320);
    return () => clearTimeout(timer);
  }, [map, sizeKey]);
  return null;
}

export default function TrackingMap({ order, follow, sizeKey }) {
  const home = order.delivery_point;
  const route = order.route;
  const hasRoute = Boolean(route && order.restaurant_point);
  const restaurantIcon = useMemo(() => placeIcon(order.restaurant_emoji), [order.restaurant_emoji]);
  // The route array is a new object on every poll: keep the first one (it's frozen on the order).
  const routeRef = useRef(null);
  if (hasRoute && !routeRef.current) routeRef.current = route;

  if (!home) {
    return <div className="grid h-full place-items-center bg-stone-100 text-sm text-stone-500">No map for this order.</div>;
  }
  return (
    <MapContainer
      center={home}
      zoom={15}
      className="h-full w-full"
      scrollWheelZoom
      zoomControl={false}
      attributionControl
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        // OSM's tile policy needs a Referer; this sends just our site's address, even if the
        // page or the tunnel says "no-referrer" (else OSM shows its "403 Access blocked" tile).
        referrerPolicy="strict-origin-when-cross-origin"
      />
      {!hasRoute && <KeepSize sizeKey={sizeKey} />}
      <Marker position={home} icon={PIN_ICON} keyboard={false}>
        <Tooltip permanent direction="top" offset={[0, -32]} className="font-semibold">
          {order.delivery_label}
        </Tooltip>
      </Marker>
      {hasRoute && (
        <>
          <Marker position={order.restaurant_point} icon={restaurantIcon} keyboard={false}>
            <Tooltip direction="top" offset={[0, -18]}>
              {order.restaurant_name}
            </Tooltip>
          </Marker>
          <RiderLayer route={routeRef.current} progress={order.rider_progress} follow={follow} sizeKey={sizeKey} />
        </>
      )}
    </MapContainer>
  );
}
