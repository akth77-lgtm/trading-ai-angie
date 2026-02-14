import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "/trading-ai-angie/",
  plugins: [react()],
  server: {
    port: 5173,
  },
});
