import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the API runs on port 8000. Vite passes these calls to it, so
// the browser sees one address and no CORS settings are needed.
const api = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/tickets": api, "/reviews": api, "/customer/api": api } },
});
