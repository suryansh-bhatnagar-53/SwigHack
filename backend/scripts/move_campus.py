"""Move the whole mock world (campus spots + mock restaurants) to a new campus centre.

Every spot and restaurant keeps its distance and direction from the campus centre;
only the centre moves. Menus are not touched.

Usage (from backend/):
    .venv\\Scripts\\python scripts/move_campus.py 30.2683 77.9944
Then restart the backend. Check the result with:  .venv\\Scripts\\python -m pytest -q
"""
import json
import math
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"
CAMPUS_FILE = APP_DIR / "data" / "campus.json"
RESTAURANTS_FILE = APP_DIR / "mock_data" / "restaurants.json"


def shift(lat: float, lng: float, old_centre: tuple, new_centre: tuple) -> tuple:
    """Move one point so it sits the same km north/south and east/west of the new centre."""
    old_lat, old_lng = old_centre
    new_lat, new_lng = new_centre
    # A degree of latitude is ~111 km everywhere, so north/south offsets copy across as-is.
    moved_lat = new_lat + (lat - old_lat)
    # A degree of longitude gets shorter as you move away from the equator, so
    # rescale the east/west offset to keep the same distance in km.
    scale = math.cos(math.radians(old_lat)) / math.cos(math.radians(new_lat))
    moved_lng = new_lng + (lng - old_lng) * scale
    return round(moved_lat, 6), round(moved_lng, 6)


def _read(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write(path: Path, data) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python scripts/move_campus.py <lat> <lng>   e.g. 30.2683 77.9944")
        sys.exit(1)
    new_centre = (float(sys.argv[1]), float(sys.argv[2]))
    if not (-90 <= new_centre[0] <= 90 and -180 <= new_centre[1] <= 180):
        print("Latitude must be -90..90 and longitude -180..180.")
        sys.exit(1)

    campus = _read(CAMPUS_FILE)
    old_centre = (campus["centre"]["lat"], campus["centre"]["lng"])
    for spot in campus["spots"]:
        spot["lat"], spot["lng"] = shift(spot["lat"], spot["lng"], old_centre, new_centre)
    campus["centre"] = {"lat": new_centre[0], "lng": new_centre[1]}
    campus["is_placeholder_location"] = False
    campus["_note"] = "Campus centre set with scripts/move_campus.py. Spot names and gate times are editable."

    restaurants = _read(RESTAURANTS_FILE)
    for restaurant in restaurants:
        restaurant["lat"], restaurant["lng"] = shift(restaurant["lat"], restaurant["lng"], old_centre, new_centre)

    _write(CAMPUS_FILE, campus)
    _write(RESTAURANTS_FILE, restaurants)
    print(f"Moved {len(campus['spots'])} spots and {len(restaurants)} restaurants "
          f"from {old_centre} to {new_centre}. Restart the backend to load them.")


if __name__ == "__main__":
    main()
