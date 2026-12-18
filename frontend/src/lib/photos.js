// Which photo to show for a restaurant or a dish.
//
// Rule (CLAUDE.md "Design", changed 18 Dec): every photo is one of OUR Wikimedia Commons files, credited
// in IMAGE_CREDITS.md and labelled "Illustrative photos". We never show Swiggy's images.
//   - Mock restaurants/dishes (ids "r-…"/"m-…"): the hand-matched photo from mockPhotos.json first.
//   - Anything else (mock dishes without a match, every Swiggy dish): the photo of the food TYPE the
//     dish name says ("… Biryani" -> our biryani photo, "Gulab Jamun" -> our dessert photo), else the
//     restaurant's food category photo. An emoji only if nothing matches at all.
//   - Swiggy restaurants: their food category's photo (the backend sends category_id).
import MOCK_PHOTOS from "./mockPhotos.json";

const isMock = (thing) => thing?.data_source === "mock";

// Words in a dish name (or its menu section) -> one of our food categories (categories.json ids, whose
// photo we show). Checked IN ORDER, so "Chicken Tikka Kathi Roll" is a roll before it is a tikka.
const FOOD_WORDS = [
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

function categoryForText(text) {
  const words = ` ${text.toLowerCase().replace(/[^a-z]+/g, " ")} `;
  for (const [categoryId, keys] of FOOD_WORDS) {
    if (keys.some((key) => words.includes(` ${key}`))) return categoryId; // a word that STARTS with the key
  }
  return null;
}

const imageOf = (categories, id) => categories.find((c) => c.id === id)?.image ?? null;

/** Big photo for a restaurant card / header, or null (show the emoji). */
export function restaurantPhoto(restaurant, categories = []) {
  if (isMock(restaurant)) return MOCK_PHOTOS.restaurants[restaurant.id]?.cover ?? null;
  return (
    imageOf(categories, restaurant.category_id) ??
    imageOf(categories, categoryForText(`${restaurant.name} ${restaurant.cuisines.join(" ")}`))
  );
}

/** [{src, label}] photos of the place itself ("Inside the outlet", "Kitchen"); mock only. */
export function placePhotos(restaurant) {
  if (!isMock(restaurant)) return [];
  return MOCK_PHOTOS.restaurants[restaurant.id]?.places ?? [];
}

/** A dish's photo (see the rule at the top), or null (show its emoji). */
export function dishPhoto(item, restaurant = null, categories = []) {
  if (isMock(item) && MOCK_PHOTOS.dishes[item.id]) return MOCK_PHOTOS.dishes[item.id];
  return (
    imageOf(categories, categoryForText(item.name)) ??
    imageOf(categories, categoryForText(item.section ?? "")) ??
    (restaurant ? restaurantPhoto({ ...restaurant, data_source: "live" }, categories) : null)
  );
}

/** True when the dish's photo is a stand-in for its food type, not a photo of that very dish. */
export function isTypePhoto(item) {
  return !(isMock(item) && MOCK_PHOTOS.dishes[item.id]);
}
