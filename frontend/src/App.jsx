// All pages and their URLs. Each phase adds or replaces a line here.
import { Route, Routes } from "react-router";
import AppLayout from "./components/layout/AppLayout.jsx";
import CartPage from "./pages/CartPage.jsx";
import CategoryPage from "./pages/CategoryPage.jsx";
import ConfirmOrderPage from "./pages/ConfirmOrderPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import JoinPage from "./pages/JoinPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import OrderPage from "./pages/OrderPage.jsx";
import OrdersPage from "./pages/OrdersPage.jsx";
import RestaurantPage from "./pages/RestaurantPage.jsx";
import SquadPage from "./pages/SquadPage.jsx";
import ApkaAiPage from "./pages/ApkaAiPage.jsx";
import StatusPage from "./pages/StatusPage.jsx";

export default function App() {
  return (
    <Routes>
      {/* AppLayout = sidebar (768px+) or bottom nav (phones) + top bar + footer around every page */}
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        <Route path="restaurant/:id" element={<RestaurantPage />} />
        <Route path="category/:id" element={<CategoryPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="squad" element={<SquadPage />} />
        <Route path="join/:code" element={<JoinPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="cart/confirm" element={<ConfirmOrderPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="orders/:id" element={<OrderPage />} />
        <Route path="ai" element={<ApkaAiPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
