// Entry point: mounts the React app into <div id="root"> in index.html.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext.jsx";
import { CartProvider } from "./context/CartContext.jsx";
import { LocationProvider } from "./context/LocationContext.jsx";
import { NeedByProvider } from "./context/NeedByContext.jsx";
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      {/* Every page can read: the delivery location + campus data, the "need by" deadline,
          who is logged in, and my current cart (the cart needs the other three, so it's inside). */}
      <LocationProvider>
        <NeedByProvider>
          <AuthProvider>
            <CartProvider>
              <App />
            </CartProvider>
          </AuthProvider>
        </NeedByProvider>
      </LocationProvider>
    </BrowserRouter>
  </StrictMode>,
);
