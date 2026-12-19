// Which photo to show for a restaurant or a dish.
//
// Rule (CLAUDE.md "Design", changed 18 Dec; veg rule 19 Dec): every photo is one of OUR Wikimedia Commons
// files, credited in IMAGE_CREDITS.md and labelled "Illustrative photos". We never show Swiggy's images.
//   - Mock restaurants/dishes (ids "r-…"/"m-…"): the hand-matched photo from mockPhotos.json first.
//   - Anything else (mock dishes without a match, every Swiggy dish): a photo of the food TYPE the dish
//     name says ("… Biryani" -> one of our biryani photos), else its menu section's type, else the
//     restaurant's photo. A name with a known type but no allowed photo shows its emoji (not some other food).
//   - Swiggy restaurants: one of their food category's photos (the backend sends category_id).
//   - Veg food (a veg dish, or any dish/photo of a place with veg_photos_only) only ever gets veg photos.
//   - Restaurant cards in a list avoid their neighbours' photos where the category has more than one.
// The rules themselves are in photoPick.js (tested by backend/tests/test_photos.py).
import MOCK_PHOTOS from "./mockPhotos.json";
import { categoryForText, photoOptions, photosInOrder, pickPhoto } from "./photoPick.js";

const isMock = (thing) => thing?.data_source === "mock";
const findCategory = (categories, id) => (id ? categories.find((c) => c.id === id) : null);

/** Big photo for a restaurant card / header, or null (show the emoji). `recent`: see photoPick.pickPhoto. */
export function restaurantPhoto(restaurant, categories = [], recent = []) {
  if (isMock(restaurant)) return MOCK_PHOTOS.restaurants[restaurant.id]?.cover ?? null;
  const veg = restaurant.veg_photos_only || restaurant.pure_veg ? true : null;
  const byText = categoryForText(`${restaurant.name} ${restaurant.cuisines.join(" ")}`);
  for (const id of [restaurant.category_id, byText]) {
    const src = pickPhoto(photoOptions(findCategory(categories, id), veg), restaurant.id, recent);
    if (src) return src;
  }
  return null;
}

/** Photos for restaurant cards in the order they are shown: Map id -> src (neighbours differ where possible). */
export function restaurantPhotosInOrder(restaurants, categories) {
  return photosInOrder(restaurants, (r, recent) => restaurantPhoto(r, categories, recent));
}

/** [{src, label}] photos of the place itself ("Inside the outlet", "Kitchen"); mock only. */
export function placePhotos(restaurant) {
  if (!isMock(restaurant)) return [];
  return MOCK_PHOTOS.restaurants[restaurant.id]?.places ?? [];
}

/**
 * A dish's photo (see the rule at the top), or null (show its emoji). Always the FIRST allowed photo of
 * its type: no variety here, because a category is broad ("North Indian" has paneer, dal and naan
 * photos) and a dish should look like itself. Variety is for restaurant cards only.
 */
export function dishPhoto(item, restaurant = null, categories = []) {
  if (isMock(item) && MOCK_PHOTOS.dishes[item.id]) return MOCK_PHOTOS.dishes[item.id];
  // Swiggy treats a dish with no veg mark as non-veg, so a veg-only place's dishes count as veg here.
  const veg = item.is_veg || restaurant?.veg_photos_only || restaurant?.pure_veg ? true : false;
  const firstPhoto = (categoryId) => photoOptions(findCategory(categories, categoryId), veg)[0] ?? null;
  const byName = categoryForText(item.name);
  if (byName) return firstPhoto(byName); // a known food type with no allowed photo -> its emoji
  const bySection = categoryForText(item.section ?? "");
  const src = bySection ? firstPhoto(bySection) : null;
  if (src || !restaurant) return src;
  // The restaurant's own category photo, as a Swiggy place (mock covers are of the place, not a dish).
  return restaurantPhoto({ ...restaurant, data_source: "live", veg_photos_only: veg || restaurant.veg_photos_only }, categories);
}

/** A category's tile photo: its usual one, or its first veg photo while "VEG" is on (null = emoji). */
export function categoryPhoto(category, vegOnly = false) {
  if (!vegOnly) return category.image;
  return photoOptions(category, true)[0] ?? null;
}

/** True when the dish's photo is a stand-in for its food type, not a photo of that very dish. */
export function isTypePhoto(item) {
  return !(isMock(item) && MOCK_PHOTOS.dishes[item.id]);
}
