"""Photos (19 Dec veg rule): veg food never gets a photo that shows meat, fish or egg, and neighbouring
cards get different photos where we have more than one.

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
out.types = ["Veg Dum Biryani", "Paneer Tikka Kathi Roll", "Veg Hakka Noodles", "Jain Thali"].map(pick.categoryForText);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def picks():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node isn't installed (the frontend needs it anyway)")
    cats = [c.model_dump() for c in categories.all_categories()]
    run = subprocess.run(
        [node, "--input-type=module", "-e", NODE_SCRIPT, PHOTO_PICK.as_uri()],
        input=json.dumps(cats), capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    return json.loads(run.stdout)


def veg_srcs(category_id: str) -> set[str]:
    return {p.src for p in categories.find(category_id).photos if p.veg}


def test_veg_food_only_ever_gets_veg_photos(picks):
    for category in categories.all_categories():
        allowed = veg_srcs(category.id)
        for chosen in picks["veg"][category.id] + picks["vegAfterRecent"][category.id]:
            if allowed:
                assert chosen in allowed, f"{category.id}: veg food got {chosen}"
            else:
                assert chosen is None, f"{category.id} has no veg photo, so veg food gets the emoji"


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
    assert picks["types"] == ["biryani", "rolls", "noodles", "thali"]
