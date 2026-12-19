"""Photos (19 Dec veg rule): veg food never gets a photo that shows meat, fish or egg, and neighbouring
cards get different photos where we have more than one. Fallback order (19 Dec): the food's own allowed
photo -> the restaurant's place photo (no meat in it) -> a neutral veg meal -> the emoji only if a file
fails to load. With VEG on, meat-only category tiles (Seafood, `meat_only`) are hidden instead.

What a photo SHOWS is recorded by hand in frontend/public/images/credits.json ("shows_meat", checked by
eye; unclear photos count as meat). These tests check our data against it, the backend's veg-only rule,
and the browser's picking rules in frontend/src/lib/photoPick.js (run with Node, like the browser does).
"""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from app.schemas import Restaurant, SwiggyFacts
from app.services import cards, categories
from app.services.campus import get_campus

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "frontend" / "public"
PHOTO_PICK = ROOT / "frontend" / "src" / "lib" / "photoPick.js"
CREDITS = json.loads((PUBLIC / "images" / "credits.json").read_text(encoding="utf-8"))
MOCK_PHOTOS = json.loads((ROOT / "frontend" / "src" / "lib" / "mockPhotos.json").read_text(encoding="utf-8"))
MOCK_DATA = ROOT / "backend" / "app" / "mock_data"
CENTRE = get_campus().centre
KIND_OF_FOLDER = {"dishes": "dish", "restaurants": "restaurant", "places": "place"}


def credit_of(src: str) -> dict:
    """The credits.json entry of a photo path like /images/dishes/m-bz-3.jpg."""
    path = Path(src)
    return CREDITS[f"{KIND_OF_FOLDER[path.parent.name]}:{path.stem}"]


def shows_no_meat(src: str) -> bool:
    """True only when a person checked the photo and found no meat, fish or egg (missing = not checked)."""
    return credit_of(src).get("shows_meat") is False


def a_restaurant(cuisines: list[str], pure_veg: bool = False, swiggy: bool = False) -> Restaurant:
    facts = SwiggyFacts(is_open=True, eta_minutes=30, eta_low=25, eta_high=30) if swiggy else None
    return Restaurant(id="x", name="Somewhere", emoji="🍽️", cuisines=cuisines, pure_veg=pure_veg,
                      cost_for_two=300, swiggy=facts, data_source="live" if swiggy else "mock")


# --- Our data ----------------------------------------------------------------------------------------


def test_category_photos_are_flagged_as_what_they_show():
    for category in categories.all_categories():
        assert category.photos, category.id
        assert category.image == category.photos[0].src, f"{category.id}: the tile photo comes first"
        sources = []
        for photo in category.photos:
            assert (PUBLIC / photo.src.lstrip("/")).is_file(), photo.src
            credit = credit_of(photo.src)
            assert "shows_meat" in credit, f"{photo.src}: nobody checked what this photo shows"
            assert photo.veg == (not credit["shows_meat"]), f"{category.id}: {photo.src} veg flag is wrong"
            sources.append(credit["file"])
        # Copies of one Commons file look identical, so they would add no variety.
        assert len(sources) == len(set(sources)), f"{category.id} lists one photo twice"


def test_categories_api_sends_the_photos(client):
    body = client.get("/api/categories").json()
    biryani = next(c for c in body if c["id"] == "biryani")
    assert any(p["veg"] for p in biryani["photos"]) and any(not p["veg"] for p in biryani["photos"])
    assert {c["id"] for c in body if c["meat_only"]} == {"seafood"}


def test_only_meat_only_categories_lack_a_veg_photo():
    # With VEG on a meat-only tile is hidden; every other tile must have a veg photo of its own food,
    # so no tile ever needs the neutral stand-in.
    for category in categories.all_categories():
        has_veg_photo = any(p.veg for p in category.photos)
        if category.meat_only:
            assert not has_veg_photo, f"{category.id} is meat-only but has a veg photo"
        else:
            assert has_veg_photo, f"{category.id} needs a veg photo (or meat_only: true)"


def test_veg_mock_dishes_and_pure_veg_mock_places_never_show_meat():
    menus = {m["id"]: m for m in json.loads((MOCK_DATA / "menus.json").read_text(encoding="utf-8"))}
    for dish_id, src in MOCK_PHOTOS["dishes"].items():
        if menus[dish_id]["is_veg"]:
            assert shows_no_meat(src), f"veg dish {dish_id} ({menus[dish_id]['name']}) has a meat photo"
    for r in json.loads((MOCK_DATA / "restaurants.json").read_text(encoding="utf-8")):
        if not r["pure_veg"]:
            continue
        photos = MOCK_PHOTOS["restaurants"].get(r["id"], {})
        srcs = ([photos["cover"]] if photos.get("cover") else []) + [p["src"] for p in photos.get("places", [])]
        for src in srcs:
            assert shows_no_meat(src), f"pure-veg {r['id']} shows {src}"


def test_place_photos_say_whether_they_show_meat():
    # A place photo may stand in for veg food only when it shows no meat (photoPick.placeStandIn).
    for photos in MOCK_PHOTOS["restaurants"].values():
        for place in photos.get("places", []):
            assert (PUBLIC / place["src"].lstrip("/")).is_file(), place["src"]
            assert place.get("veg") == shows_no_meat(place["src"]), f"{place['src']}: veg flag is wrong"


# --- The backend's veg-only rule ----------------------------------------------------------------------


def test_veg_only_places_include_jain_and_similar_cuisines():
    assert categories.veg_photos_only(a_restaurant(["Biryani"], pure_veg=True))
    assert categories.veg_photos_only(a_restaurant(["Jain", "North Indian"]))
    assert categories.veg_photos_only(a_restaurant([" pure veg "]))
    assert categories.veg_photos_only(a_restaurant(["Vegan"]))
    assert not categories.veg_photos_only(a_restaurant(["Biryani", "Hyderabadi"]))


def test_cards_say_veg_photos_only(client):
    near = {"lat": CENTRE.lat, "lng": CENTRE.lng}
    for card in client.get("/api/restaurants", params=near).json()["restaurants"]:
        assert card["veg_photos_only"] == card["pure_veg"], card["id"]  # no Jain places in mock data
    # A Swiggy place marked "Jain" but not "veg" (Swiggy left it unset) still gets only veg photos.
    jain = cards.to_card(a_restaurant(["Jain", "North Indian"], swiggy=True), CENTRE.lat, CENTRE.lng,
                         datetime(2026, 12, 19, 20, 0), None)
    assert jain.veg_photos_only and not jain.pure_veg and jain.category_id == "north-indian"


# --- The browser's picking rules (frontend/src/lib/photoPick.js) --------------------------------------

NODE_SCRIPT = """
const pick = await import(process.argv[1]);
let text = "";
for await (const chunk of process.stdin) text += chunk;
const cats = JSON.parse(text);
const seeds = Array.from({ length: 25 }, (_, i) => `place-${i}`);
const out = { veg: {}, vegAfterRecent: {}, nonVegDish: {} };
for (const c of cats) {
  const vegOptions = pick.photoOptions(c, true);
  out.veg[c.id] = seeds.map((s) => pick.pickPhoto(vegOptions, s));
  // even when every veg photo was just shown, the pick stays veg
  out.vegAfterRecent[c.id] = seeds.map((s) => pick.pickPhoto(vegOptions, s, [...vegOptions, ...vegOptions]));
  out.nonVegDish[c.id] = pick.photoOptions(c, false);
}
const rowOf = (id, veg, n) => {
  const c = cats.find((x) => x.id === id);
  const things = Array.from({ length: n }, (_, i) => ({ id: `swiggy-${id}-${i}` }));
  return [...pick.photosInOrder(things, (t, recent) => pick.pickPhoto(pick.photoOptions(c, veg), t.id, recent)).values()];
};
out.vegNorthIndianRow = rowOf("north-indian", true, 9);
out.anyBiryaniRow = rowOf("biryani", null, 9);
out.types = ["Veg Dum Biryani", "Paneer Tikka Kathi Roll", "Veg Hakka Noodles", "Jain Thali", "Malabar Parotta (2)",
  "Appam with Veg Stew (2)"].map(pick.categoryForText);
out.neutral = pick.NEUTRAL_PHOTO;

// Fallback order for food with no allowed photo of its own type (seafood has no veg photo)
const cat = (id) => cats.find((c) => c.id === id);
const momoLab = { id: "r-momo-lab", name: "Momo Lab", cuisines: ["Tibetan"], category_id: "momos", data_source: "mock" };
const momoPlaces = [{ src: "/images/places/r-momo-lab-1.jpg", veg: false }, { src: "/images/places/r-momo-lab-2.jpg", veg: true }];
const swiggyVeg = { id: "123", name: "Ocean Bites", cuisines: ["Seafood"], category_id: "seafood", pure_veg: true, data_source: "live" };
const vegFish = { id: "d1", name: "Veg Fish Fingers", is_veg: true, section: "Starters", data_source: "live" };
out.order = {
  vegDishPlace: pick.chooseDishPhoto(vegFish, momoLab, cats, null, momoPlaces),
  vegDishNoPlace: pick.chooseDishPhoto(vegFish, swiggyVeg, cats, null, []),
  meatDish: pick.chooseDishPhoto({ ...vegFish, name: "Fish Fingers", is_veg: false }, momoLab, cats, null, momoPlaces),
  handMatched: pick.chooseDishPhoto(vegFish, momoLab, cats, "/images/dishes/m-ml-1.jpg", momoPlaces),
  vegPlaceCard: pick.chooseRestaurantPhoto(swiggyVeg, cats),
  tileNoodlesVegOn: pick.chooseCategoryTile(cat("noodles"), true),
  tileSeafoodVegOff: pick.chooseCategoryTile(cat("seafood"), false),
};
out.tiles = {
  vegOn: pick.categoryTiles(cats, true).map((c) => c.id),
  vegOff: pick.categoryTiles(cats, false).map((c) => c.id),
};
console.log(JSON.stringify(out));
"""


def run_node(script: str, payload) -> dict:
    """Run `script` (ES module) with photoPick.js's URL as argv[1] and `payload` as JSON on stdin."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node isn't installed (the frontend needs it anyway)")
    run = subprocess.run(
        [node, "--input-type=module", "-e", script, PHOTO_PICK.as_uri()],
        input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    return json.loads(run.stdout)


@pytest.fixture(scope="module")
def picks():
    return run_node(NODE_SCRIPT, [c.model_dump() for c in categories.all_categories()])


def veg_srcs(category_id: str) -> set[str]:
    return {p.src for p in categories.find(category_id).photos if p.veg}


def test_veg_food_only_ever_gets_veg_photos(picks):
    for category in categories.all_categories():
        allowed = veg_srcs(category.id)
        for chosen in picks["veg"][category.id] + picks["vegAfterRecent"][category.id]:
            if allowed:
                assert chosen in allowed, f"{category.id}: veg food got {chosen}"
            else:
                assert chosen is None, f"{category.id} has no veg photo: the caller falls back (place, neutral)"


def test_a_non_veg_dish_gets_a_meat_photo_when_the_category_has_one(picks):
    biryani_meat = {p.src for p in categories.find("biryani").photos if not p.veg}
    assert set(picks["nonVegDish"]["biryani"]) == biryani_meat
    assert picks["nonVegDish"]["pizza"]  # no meat photo of pizza: any pizza photo will do


def test_neighbouring_cards_get_different_photos_where_possible(picks):
    row = picks["vegNorthIndianRow"]
    assert set(row) <= veg_srcs("north-indian")
    # three veg photos: any three cards in a row are all different
    assert all(len(set(row[i:i + 3])) == 3 for i in range(len(row) - 2)), row
    biryani = picks["anyBiryaniRow"]
    assert all(a != b for a, b in zip(biryani, biryani[1:])), biryani


def test_dish_names_map_to_food_types(picks):
    assert picks["types"] == ["biryani", "rolls", "noodles", "thali", "paratha", "south-indian"]


def test_the_neutral_photo_is_a_veg_meal(picks):
    neutral = picks["neutral"]
    assert (PUBLIC / neutral.lstrip("/")).is_file() and shows_no_meat(neutral)


def test_fallback_order_food_then_place_then_neutral(picks):
    order = picks["order"]
    # A veg dish whose type has no veg photo gets the place's photo, but never one that shows meat:
    # Momo Lab's first place photo has raw mince in it, so its empty kitchen stands in.
    assert order["vegDishPlace"] == "/images/places/r-momo-lab-2.jpg"
    assert order["vegDishNoPlace"] == picks["neutral"]  # Swiggy places have no place photos
    assert order["meatDish"] in {p.src for p in categories.find("seafood").photos}  # its own type first
    assert order["handMatched"] == "/images/dishes/m-ml-1.jpg"
    assert order["vegPlaceCard"] == picks["neutral"]  # a pure-veg seafood place: no veg seafood photo
    assert order["tileNoodlesVegOn"] in veg_srcs("noodles")
    assert order["tileSeafoodVegOff"] == categories.find("seafood").image


def test_veg_on_hides_meat_only_tiles(picks):
    every = [c.id for c in categories.all_categories()]
    assert picks["tiles"]["vegOff"] == every  # VEG off: all of them, in our order
    assert picks["tiles"]["vegOn"] == [i for i in every if i != "seafood"]  # VEG on: no Seafood tile


APP_SCRIPT = """
const pick = await import(process.argv[1]);
let text = "";
for await (const chunk of process.stdin) text += chunk;
const { cats, mock, menus } = JSON.parse(text);
// The same calls photos.js makes (it only adds the data from mockPhotos.json).
const places = (r) => (r.data_source === "mock" ? mock.restaurants[r.id]?.places ?? [] : []);
const out = { cards: [], dishes: [], tiles: [] };
for (const { restaurant: r, sections } of menus) {
  const cover = r.data_source === "mock" ? mock.restaurants[r.id]?.cover ?? null : null;
  const bubble = pick.chooseRestaurantPhoto(r, cats, cover);
  out.cards.push({ id: r.id, veg: pick.vegOnlyPlace(r), big: places(r)[0]?.src ?? bubble, bubble });
  for (const s of sections) {
    for (const item of s.items) {
      const hand = item.data_source === "mock" ? mock.dishes[item.id] ?? null : null;
      out.dishes.push({ id: item.id, name: item.name, veg: item.is_veg || pick.vegOnlyPlace(r),
        src: pick.chooseDishPhoto(item, r, cats, hand, places(r)) });
    }
  }
}
for (const vegOn of [false, true]) {
  for (const c of pick.categoryTiles(cats, vegOn)) out.tiles.push({ id: c.id, vegOn, src: pick.chooseCategoryTile(c, vegOn) });
}
console.log(JSON.stringify(out));
"""


def test_every_mock_card_dish_and_tile_has_a_photo_and_veg_food_never_shows_meat(client):
    near = {"lat": CENTRE.lat, "lng": CENTRE.lng}
    cards_ = client.get("/api/restaurants", params=near).json()["restaurants"]
    menus = [client.get(f"/api/restaurants/{c['id']}", params=near).json() for c in cards_]
    out = run_node(APP_SCRIPT, {"cats": client.get("/api/categories").json(), "mock": MOCK_PHOTOS, "menus": menus})
    assert len(out["cards"]) == 15 and len(out["dishes"]) > 100

    for card in out["cards"]:
        for src in (card["big"], card["bubble"]):
            assert src and (PUBLIC / src.lstrip("/")).is_file(), card
            if card["veg"]:
                assert shows_no_meat(src), f"pure-veg {card['id']} shows {src}"
    for dish in out["dishes"]:
        assert dish["src"] and (PUBLIC / dish["src"].lstrip("/")).is_file(), dish
        if dish["veg"]:
            assert shows_no_meat(dish["src"]), f"veg dish {dish['name']} shows {dish['src']}"
    for tile in out["tiles"]:
        assert tile["src"], tile
        if tile["vegOn"]:
            # a veg photo of the tile's OWN food (never the neutral stand-in), and no Seafood tile at all
            assert tile["src"] in veg_srcs(tile["id"]), f"VEG on: tile {tile['id']} shows {tile['src']}"
    veg_on = {t["id"] for t in out["tiles"] if t["vegOn"]}
    veg_off = {t["id"] for t in out["tiles"] if not t["vegOn"]}
    assert len(veg_off) == 15 and veg_on == veg_off - {"seafood"}

    # The photos that showed meat on veg food (19 Dec) now have safe stand-ins of the right food.
    by_name = {d["name"]: d["src"] for d in out["dishes"]}
    assert by_name["Veg Hakka Noodles"] in veg_srcs("noodles")
    assert by_name["Malabar Parotta (2)"] in veg_srcs("paratha")
    assert by_name["Appam with Veg Stew (2)"] in veg_srcs("south-indian")
    maggi = next(c for c in out["cards"] if c["id"] == "r-midnight-maggi")
    assert maggi["bubble"] in veg_srcs("noodles")
