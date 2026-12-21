// The map inside the location picker: OpenStreetMap tiles (Leaflet), a draggable 📍 pin, tap to
// move it, and orange dots for campus spots near the pin. It only reports where the pin is
// (onMove); the picker decides what to call that place. No API key: tiles come straight from
// OpenStreetMap, with their credit line, like the team's reference project.
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";

// An emoji pin instead of Leaflet's default image marker (whose image paths break with bundlers).
const PIN_ICON = L.divIcon({
  html: '<div style="font-size:34px;line-height:34px;filter:drop-shadow(0 2px 2px rgba(0,0,0,.3))">📍</div>',
  className: "",
  iconSize: [34, 34],
  iconAnchor: [17, 34], // the tip of the pin sits on the chosen point
});

function MoveOnTap({ onMove }) {
  useMapEvents({ click: (event) => onMove({ lat: event.latlng.lat, lng: event.latlng.lng }, "map") });
  return null;
}

// Leaflet measures its box once; the sheet slides in, so measure again after it settles.
function FixSizeAfterOpen() {
  const map = useMap();
  useEffect(() => {
    const timer = setTimeout(() => map.invalidateSize(), 250);
    return () => clearTimeout(timer);
  }, [map]);
  return null;
}

// Search results and GPS move the pin from outside the map: follow them.
function FollowPin({ pin, flyKey }) {
  const map = useMap();
  useEffect(() => {
    if (flyKey) map.flyTo([pin.lat, pin.lng], Math.max(map.getZoom(), 16));
    // Only when flyKey changes (a jump), not on every drag.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [flyKey, map]);
  return null;
}

/** pin = {lat, lng}; flyKey changes when the pin jumps (search/GPS); spots = campus spots to show. */
export default function MapPicker({ pin, flyKey, spots, onMove }) {
  return (
    // `isolate` keeps Leaflet's own z-indexes (400-1000) inside the map, under the sheet's buttons.
    <div className="isolate h-[32dvh] min-h-[200px] overflow-hidden rounded-xl border border-stone-200 md:h-[360px]">
      <MapContainer center={[pin.lat, pin.lng]} zoom={15} className="h-full w-full" scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          // OSM's tile policy needs a Referer; this sends just our site's address, even if the
          // page or the tunnel says "no-referrer" (else OSM shows its "403 Access blocked" tile).
          referrerPolicy="strict-origin-when-cross-origin"
        />
        <FixSizeAfterOpen />
        <FollowPin pin={pin} flyKey={flyKey} />
        <MoveOnTap onMove={onMove} />

        {spots.map((spot) => (
          <CircleMarker
            key={spot.id}
            center={[spot.lat, spot.lng]}
            radius={7}
            pathOptions={{ color: "#cc4a06", fillColor: "#e8590c", fillOpacity: 0.85, weight: 2 }}
            eventHandlers={{ click: () => onMove({ lat: spot.lat, lng: spot.lng }, "spot") }}
          >
            <Tooltip direction="top" offset={[0, -6]}>
              {spot.name}
            </Tooltip>
          </CircleMarker>
        ))}

        <Marker
          position={[pin.lat, pin.lng]}
          icon={PIN_ICON}
          draggable
          eventHandlers={{
            dragend: (event) => {
              const { lat, lng } = event.target.getLatLng();
              onMove({ lat, lng }, "map");
            },
          }}
        />
      </MapContainer>
    </div>
  );
}
