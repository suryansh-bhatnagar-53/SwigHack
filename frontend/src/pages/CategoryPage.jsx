// A food category (e.g. /category/momos): the restaurants near you that serve it, with the same
// deadline bar, filter pills and photo cards as the home page. The backend decides which
// restaurants belong (GET /api/restaurants?category=ID, services/categories.py).
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import DeadlineBar, { countBadges } from "../components/discovery/DeadlineBar.jsx";
import { EmptyState, RestaurantExplorer } from "../components/discovery/Explorer.jsx";
import DataSourceBadge from "../components/ui/DataSourceBadge.jsx";
import AreaNote from "../components/discovery/AreaNote.jsx";
import FoodImage from "../components/ui/FoodImage.jsx";
import { useNeedBy } from "../context/NeedByContext.jsx";
import { useCategories } from "../lib/useCategories.js";
import { categoryPhoto } from "../lib/photos.js";
import { useVegOnly } from "../lib/useVegOnly.js";
import { useRestaurantList } from "./HomePage.jsx";

export default function CategoryPage() {
  const { id } = useParams();
  const categories = useCategories();
  const category = categories.find((c) => c.id === id);
  const { openNeedByPicker } = useNeedBy();
  const { data, error, retry } = useRestaurantList(`&category=${encodeURIComponent(id)}`);
  const [showLate, setShowLate] = useState(false);
  const [vegOnly] = useVegOnly(); // the counts follow the top bar's VEG switch, like the list
  const counts = useMemo(
    () => countBadges((data?.restaurants ?? []).filter((r) => !vegOnly || r.pure_veg)),
    [data, vegOnly],
  );
  // Seafood with VEG on: its tile is hidden on the home page, so here no fish photo either; say why.
  const meatOnlyWithVeg = vegOnly && category?.meat_only;

  return (
    <div>
      <Link to="/" className="text-sm font-semibold text-brand-600 hover:underline">
        ← Home
      </Link>
      <div className="mt-3 flex items-center gap-4">
        {category && !meatOnlyWithVeg && (
          <FoodImage
            src={categoryPhoto(category, vegOnly)}
            emoji="🍽️"
            alt={category.name}
            seed={category.id}
            emojiSize="text-3xl"
            className="h-16 w-16 shrink-0 rounded-full shadow-md ring-4 ring-white md:h-20 md:w-20"
          />
        )}
        <div className="min-w-0">
          <h1 className="text-3xl font-extrabold tracking-tight md:text-4xl">{category?.name ?? "…"}</h1>
          <p className="text-stone-600">{category?.tagline}</p>
        </div>
        {data && <DataSourceBadge source={data.data_source} className="ml-auto self-start" />}
      </div>

      <div className="mt-5">
        {meatOnlyWithVeg && (
          <p className="mb-3 rounded-xl bg-green-50 px-3 py-2 text-sm text-green-800">
            VEG is on and {category.name} is never veg, so only pure-veg places are listed here.
          </p>
        )}
        <AreaNote note={data?.area_note} />
        <DeadlineBar
          deadline={data?.deadline}
          squad={data?.squad_deadline}
          nowLabel={data?.now_label}
          counts={data ? counts : null}
          showLate={showLate}
          onToggleLate={() => setShowLate(!showLate)}
        />
      </div>

      <div className="mt-6">
        <RestaurantExplorer
          restaurants={data?.restaurants ?? null}
          error={error}
          onRetry={retry}
          deadline={data?.deadline}
          showLate={showLate}
          setShowLate={setShowLate}
          onChangeDeadline={openNeedByPicker}
          title={`Restaurants serving ${category?.name ?? "this"}`}
          filtersKey={`squadsync_filters_${id}`}
          emptyState={
            <EmptyState title={`No ${category?.name ?? "such"} places deliver here right now`}>
              <Link to="/" className="font-semibold text-brand-600 hover:underline">
                See every restaurant
              </Link>
            </EmptyState>
          }
        />
      </div>
    </div>
  );
}
