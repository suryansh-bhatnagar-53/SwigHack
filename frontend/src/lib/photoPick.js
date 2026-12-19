// The rules for picking one of OUR photos for a restaurant, a dish or a category tile.
// Plain functions with no imports, so backend/tests/test_photos.py can run this file with Node.
// photos.js connects them to our data (mockPhotos.json + the categories from /api/categories).
//
// Veg rule (19 Dec): veg food never gets a photo that shows meat, fish or egg. Each category photo
// says `veg: true|false` (categories.json) and each place photo too (mockPhotos.json), both checked
// against credits.json "shows_meat" by the test.
// Fallback order (19 Dec, team's request), for dishes, restaurants and tiles:
//   1. an allowed photo of the food itself (hand-matched mock photo, its food type, its category)
//   2. the restaurant's own place photo (inside, kitchen) when it shows no meat
//   3. NEUTRAL_PHOTO, a veg meal
//   4. the emoji, only if a photo file fails to load (FoodImage)
// Category tiles with VEG on: a meat-only food (Seafood) is hidden instead of getting a stand-in.
// Variety (restaurant cards only): a category has several photos; each card picks one by its id and
// avoids the photos of the few cards just before it. Dishes always take the first allowed photo of
// their type, so a dish looks like itself.

/** A neutral veg meal (naan, rice, dal, paneer, salad: credits.json "Vegetarian Curry.jpeg", no meat). */
export const NEUTRAL_PHOTO = "/images/dishes/m-gl-1.jpg";

// Words in a dish name (or its menu section) -> one of our food categories (categories.json ids).
// Checked IN ORDER, so "Chicken Tikka Kathi Roll" is a roll before it is a tikka.
export const FOOD_WORDS = [
  ["biryani", ["biryani", "pulao"]],
  ["pizza", ["pizza", "garlic bread"]],
  ["burgers", ["burger"]],
  ["rolls", ["roll", "wrap", "frankie", "shawarma"]],
  ["momos", ["momo", "dumpling", "dimsum"]],
  ["paratha", ["paratha", "parotta"]],
  ["thali", ["thali"]],
  ["south-indian", ["dosa", "idli", "vada", "uttapam", "sambar", "appam"]],
  ["noodles", ["noodle", "chowmein", "maggi", "hakka", "fried rice", "manchurian", "pasta", "thukpa"]],
  ["chaat", ["chaat", "pani puri", "golgappa", "pav bhaji", "samosa", "tikki", "bhel"]],
  ["desserts", ["dessert", "sweet", "cake", "mousse", "halwa", "jamun", "kheer", "brownie", "ice cream", "kulfi",
    "rasmalai", "pastry", "tres leches", "mithai", "rabri", "gulab"]],
  ["shakes", ["shake", "coffee", "smoothie", "juice", "lassi", "lemonade", "cola", "coke", "pepsi", "drink",
    "buttermilk", "ayran", "mojito", "beverage", "soda", "water", "campa"]],
  ["chai-snacks", ["chai", "tea", "poha", "snack", "sandwich", "fries", "nugget", "popcorn", "wings", "pakora",
    "lollipop", "toast"]],
  ["seafood", ["fish", "prawn", "seafood", "crab"]],
  ["north-indian", ["paneer", "chicken", "chickn", "murgh", "mutton", "gosht", "kebab", "kabab", "tikka", "curry",
    "masala", "dal", "makhani", "naan", "kulcha", "roti", "rice", "raita", "gravy", "lababdar", "korma", "egg",
    "tandoor", "indian", "meal", "combo"]],
];

/** The food category a text is about ("Veg Dum Biryani" -> "biryani"), or null. */
export function categoryForText(text) {
  const words = ` ${String(text ?? "").toLowerCase().replace(/[^a-z]+/g, " ")} `;
  for (const [categoryId, keys] of FOOD_WORDS) {
    if (keys.some((key) => words.includes(` ${key}`))) return categoryId; // a word that STARTS with the key
  }
  return null;
}

/**
 * The photos (src list) of a category that may stand for some food:
 *   veg = true  -> only veg photos (maybe none)
 *   veg = false -> a non-veg dish: its meat photos if the category has any, else all of them
 *   veg = null  -> anything (a restaurant that serves both)
 */
export function photoOptions(category, veg) {
  const photos = category?.photos ?? [];
  if (veg === true) return photos.filter((p) => p.veg).map((p) => p.src);
  if (veg === false) {
    const meat = photos.filter((p) => !p.veg);
    return (meat.length > 0 ? meat : photos).map((p) => p.src);
  }
  return photos.map((p) => p.src);
}

function hashText(text) {
  let h = 0;
  for (const ch of String(text)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h;
}

/**
 * One of `options` for `seed` (the same seed always starts at the same photo). Photos in `recent` (shown
 * on the cards just before this one, oldest first) are skipped while another option is left; if every
 * option was shown just now, the one shown longest ago wins. Null when there are no options.
 */
export function pickPhoto(options, seed, recent = []) {
  if (options.length === 0) return null;
  const start = hashText(seed) % options.length;
  const rotated = options.map((_, i) => options[(start + i) % options.length]);
  const fresh = rotated.find((src) => !recent.includes(src));
  if (fresh) return fresh;
  return rotated.reduce((best, src) => (recent.lastIndexOf(src) < recent.lastIndexOf(best) ? src : best));
}

// A grid row has up to 4 cards, so looking back 4 cards covers the card on the left and the one above.
export const LOOK_BACK = 4;

/**
 * Photos for a list shown in order (a grid, a row): Map id -> src. `choose(thing, recent)` picks one
 * photo given the photos of the LOOK_BACK things before it.
 */
export function photosInOrder(things, choose) {
  const shown = [];
  const result = new Map();
  for (const thing of things) {
    const src = choose(thing, shown.slice(-LOOK_BACK));
    result.set(thing.id, src);
    if (src) shown.push(src);
  }
  return result;
}

const findCategory = (categories, id) => (id ? categories.find((c) => c.id === id) : null);

/** A pure-veg place, or a veg-only cuisine like Jain (the backend's `veg_photos_only`). */
export const vegOnlyPlace = (restaurant) => Boolean(restaurant?.veg_photos_only || restaurant?.pure_veg);

/** A photo of the restaurant's food category (its category_id, else read from its name + cuisines), or null. */
function categoryPhotoOf(restaurant, categories, veg, recent = []) {
  const byText = categoryForText(`${restaurant.name} ${(restaurant.cuisines ?? []).join(" ")}`);
  for (const id of [restaurant.category_id, byText]) {
    const src = pickPhoto(photoOptions(findCategory(categories, id), veg), restaurant.id, recent);
    if (src) return src;
  }
  return null;
}

/** The first place photo ({src, veg}) that may stand in for food: one without meat for veg food. */
export function placeStandIn(places, veg) {
  return (places ?? []).find((p) => veg !== true || p.veg === true)?.src ?? null;
}

/**
 * Big photo for a restaurant card / the signature bubble. `cover`: its hand-matched photo (mock only).
 * The card shows the place's own photo first anyway, so after the food comes the neutral photo.
 */
export function chooseRestaurantPhoto(restaurant, categories, cover = null, recent = []) {
  if (cover) return cover;
  const veg = vegOnlyPlace(restaurant) ? true : null;
  return categoryPhotoOf(restaurant, categories, veg, recent) ?? NEUTRAL_PHOTO;
}

/**
 * A dish's photo. `handMatched`: its own mock photo (none of those shows meat on a veg dish: tested).
 * A dish whose NAME says its food type ("Veg Hakka Noodles") never gets another food's photo: without an
 * allowed photo of that type it goes straight to the place photo, then the neutral photo.
 */
export function chooseDishPhoto(item, restaurant, categories, handMatched = null, places = []) {
  if (handMatched) return handMatched;
  // Swiggy treats a dish with no veg mark as non-veg, so a veg-only place's dishes count as veg here.
  const veg = item.is_veg || vegOnlyPlace(restaurant) ? true : false;
  const first = (id) => photoOptions(findCategory(categories, id), veg)[0] ?? null;
  const byName = categoryForText(item.name);
  const food = byName
    ? first(byName)
    : first(categoryForText(item.section)) ?? (restaurant ? categoryPhotoOf(restaurant, categories, veg) : null);
  return food ?? placeStandIn(places, veg) ?? NEUTRAL_PHOTO;
}

/** The category tiles to show: with VEG on, not the meat-only ones (`meat_only`: Seafood). */
export function categoryTiles(categories, vegOnly = false) {
  return vegOnly ? categories.filter((c) => !c.meat_only) : categories;
}

/**
 * A category tile: its usual photo, or (VEG on) its first veg photo. Every tile still shown with VEG on
 * has one (tested); the neutral photo is only a safety net.
 */
export function chooseCategoryTile(category, vegOnly = false) {
  if (!vegOnly) return category.image;
  return photoOptions(category, true)[0] ?? NEUTRAL_PHOTO;
}
