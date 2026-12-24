import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

const apiTarget = process.env.GD_OS_API || "http://localhost:8000"

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/auth": apiTarget,
      "/stations": apiTarget,
      "/sessions": apiTarget,
      "/customers": apiTarget,
      "/pricing": apiTarget,
      "/reports": apiTarget,
      "/reservations": apiTarget,
      "/staff": apiTarget,
      "/audit": apiTarget,
      "/agent": apiTarget,
      "/health": apiTarget,
      "/ready": apiTarget,
      "/venue": apiTarget,
      "/time-products": apiTarget,
      "/play-apps": apiTarget,
      "/memberships": apiTarget,
      "/wallet": apiTarget,
      "/covers": apiTarget,
    },
  },
})
