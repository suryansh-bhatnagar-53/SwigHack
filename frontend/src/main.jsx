// Entry point: mounts the React app into <div id="root"> in index.html.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import App from "./App.jsx";
import { LocationProvider } from "./context/LocationContext.jsx";
import { NeedByProvider } from "./context/NeedByContext.jsx";
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      {/* Every page can read the delivery location, campus data and the "need by" deadline */}
      <LocationProvider>
        <NeedByProvider>
          <App />
        </NeedByProvider>
      </LocationProvider>
    </BrowserRouter>
  </StrictMode>,
);
