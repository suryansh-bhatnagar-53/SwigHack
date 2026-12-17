// All pages and their URLs. Each phase adds or replaces a line here.
import { Route, Routes } from "react-router";
import AppLayout from "./components/layout/AppLayout.jsx";
import ComingSoon from "./pages/ComingSoon.jsx";
import HomePage from "./pages/HomePage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import RestaurantPage from "./pages/RestaurantPage.jsx";
import StatusPage from "./pages/StatusPage.jsx";

export default function App() {
  return (
    <Routes>
      {/* AppLayout = top bar + footer + mobile bottom nav around every page */}
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        <Route path="restaurant/:id" element={<RestaurantPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route
          path="squad"
          element={<ComingSoon emoji="👥" title="Your squad" phase={4} text="Start a group order or join one with a 6-character code." />}
        />
        <Route
          path="cart"
          element={<ComingSoon emoji="🛒" title="Your cart" phase={4} text="Solo or group: see who added what, and split shared dishes." />}
        />
        <Route
          path="orders"
          element={<ComingSoon emoji="🧾" title="Your orders" phase={6} text="Track the rider live and see your past orders." />}
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
