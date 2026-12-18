// The food categories ("What's on your mind?"), fetched once per page load and shared by every
// component that asks (they never change while the app runs). [] until they arrive or if it fails:
// the app works without them, it just shows emoji instead of category photos.
import { useEffect, useState } from "react";
import { apiGet } from "../api/client.js";

let request = null; // one shared request for the whole app

export function useCategories() {
  const [categories, setCategories] = useState([]);
  useEffect(() => {
    request ??= apiGet("/api/categories").catch(() => {
      request = null; // try again next time a page asks
      return [];
    });
    let ignore = false;
    request.then((list) => !ignore && setCategories(list));
    return () => {
      ignore = true;
    };
  }, []);
  return categories;
}
