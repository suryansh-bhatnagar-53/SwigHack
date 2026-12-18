// All pages and their URLs. Each phase adds or replaces a line here.
import { Route, Routes } from "react-router";
import AppLayout from "./components/layout/AppLayout.jsx";
import CartPage from "./pages/CartPage.jsx";
import ComingSoon from "./pages/ComingSoon.jsx";
import HomePage from "./pages/HomePage.jsx";
import JoinPage from "./pages/JoinPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import RestaurantPage from "./pages/RestaurantPage.jsx";
import SquadPage from "./pages/SquadPage.jsx";
import StatusPage from "./pages/StatusPage.jsx";

export default function App() {
  return (
    <Routes>
      {/* AppLayout = top bar + footer + mobile bottom nav around every page */}
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        <Route path="restaurant/:id" element={<RestaurantPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="squad" element={<SquadPage />} />
        <Route path="join/:code" element={<JoinPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route
          path="orders"
          element={<ComingSoon emoji="🧾" title="Your orders" phase={6} text="Track the rider live and see your past orders." />}
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
