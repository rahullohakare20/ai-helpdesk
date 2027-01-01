import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import Customer from "./Customer";
import "./style.css";

const isCustomer = window.location.pathname.startsWith("/customer");
// each side has its own colours, see style.css
document.documentElement.dataset.screen = isCustomer ? "customer" : "agent";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {isCustomer ? <Customer /> : <App />}
  </StrictMode>,
);
