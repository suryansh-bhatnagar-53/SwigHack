// The rules for picking one of OUR photos for a Swiggy restaurant or a dish without its own photo.
// Plain functions with no imports, so backend/tests/test_photos.py can run this file with Node.
// photos.js connects them to our data (mockPhotos.json + the categories from /api/categories).
//
// Veg rule (19 Dec): veg food never gets a photo that shows meat, fish or egg. Each category photo
// says `veg: true|false` (categories.json, checked against credits.json "shows_meat" by the test).
// Variety (restaurant cards only): a category has several photos; each card picks one by its id and
// avoids the photos of the few cards just before it, so neighbours look different where we have enough
// photos. Dishes always take the first allowed photo of their type, so a dish looks like itself.

// Words in a dish name (or its menu section) -> one of our food categories (categories.json ids).
// Checked IN ORDER, so "Chicken Tikka Kathi Roll" is a roll before it is a tikka.
export const FOOD_WORDS = [
  ["biryani", ["biryani", "pulao"]],
  ["pizza", ["pizza", "garlic bread"]],
  ["burgers", ["burger"]],
  ["rolls", ["roll", "wrap", "frankie", "shawarma"]],
  ["momos", ["momo", "dumpling", "dimsum"]],
  ["paratha", ["paratha"]],
  ["thali", ["thali"]],
  ["south-indian", ["dosa", "idli", "vada", "uttapam", "sambar"]],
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
 *   veg = true  -> only veg photos (maybe none: then the caller shows the emoji)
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
 * Photos for a list shown in order (a grid, a row, a menu section): Map id -> src. `choose(thing, recent)`
 * picks one photo given the photos of the LOOK_BACK things before it.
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
