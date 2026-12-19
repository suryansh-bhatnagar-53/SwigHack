// Which photo to show for a restaurant, a dish or a category tile.
//
// Rule (CLAUDE.md "Design", changed 18 Dec; veg rule + fallback order 19 Dec): every photo is one of OUR
// Wikimedia Commons files, credited in IMAGE_CREDITS.md and labelled "Illustrative photos". We never show
// Swiggy's images. The rules themselves are in photoPick.js (tested by backend/tests/test_photos.py):
//   - Mock restaurants/dishes (ids "r-…"/"m-…"): the hand-matched photo from mockPhotos.json first.
//   - Else a photo of the food TYPE the dish name says ("… Biryani" -> one of our biryani photos), else
//     its menu section's type, else the restaurant's food category (Swiggy places: category_id).
//   - Else the restaurant's own place photo (no meat in it), else a neutral veg meal photo.
//   - Veg food (a veg dish, or anything of a place with veg_photos_only) only ever gets veg photos.
//   - Restaurant cards in a list avoid their neighbours' photos where the category has more than one.
//   - With "VEG" on, meat-only category tiles (Seafood) are hidden; the others show a veg photo.
import MOCK_PHOTOS from "./mockPhotos.json";
import { categoryTiles, chooseCategoryTile, chooseDishPhoto, chooseRestaurantPhoto, photosInOrder } from "./photoPick.js";

const isMock = (thing) => thing?.data_source === "mock";

/** Big photo for a restaurant card / header. `recent`: see photoPick.pickPhoto. */
export function restaurantPhoto(restaurant, categories = [], recent = []) {
  const cover = isMock(restaurant) ? MOCK_PHOTOS.restaurants[restaurant.id]?.cover : null;
  return chooseRestaurantPhoto(restaurant, categories, cover, recent);
}

/** Photos for restaurant cards in the order they are shown: Map id -> src (neighbours differ where possible). */
export function restaurantPhotosInOrder(restaurants, categories) {
  return photosInOrder(restaurants, (r, recent) => restaurantPhoto(r, categories, recent));
}

/** [{src, label, veg}] photos of the place itself ("Inside the outlet", "Kitchen"); mock only. */
export function placePhotos(restaurant) {
  if (!isMock(restaurant)) return [];
  return MOCK_PHOTOS.restaurants[restaurant.id]?.places ?? [];
}

/** A dish's photo (always the FIRST allowed photo of its type, so a dish looks like itself). */
export function dishPhoto(item, restaurant = null, categories = []) {
  const handMatched = isMock(item) ? MOCK_PHOTOS.dishes[item.id] : null;
  return chooseDishPhoto(item, restaurant, categories, handMatched, placePhotos(restaurant));
}

/** A category's tile photo: its usual one, or a veg photo while "VEG" is on. */
export const categoryPhoto = chooseCategoryTile;

/** The category tiles to show: with "VEG" on, meat-only foods (Seafood) are left out. */
export const visibleCategories = categoryTiles;

/** True when the dish's photo is a stand-in for its food type, not a photo of that very dish. */
export function isTypePhoto(item) {
  return !(isMock(item) && MOCK_PHOTOS.dishes[item.id]);
}
