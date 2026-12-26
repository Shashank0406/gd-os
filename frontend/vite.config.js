import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

const apiTarget = process.env.GD_OS_API || "http://localhost:8000"

function apiProxy() {
  return {
    target: apiTarget,
    configure(proxy) {
      proxy.on("proxyReq", (proxyReq, req) => {
        if (req.headers.host) {
          proxyReq.setHeader("X-Forwarded-Host", req.headers.host)
          proxyReq.setHeader("X-Forwarded-Proto", "http")
        }
      })
    },
  }
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/auth": apiProxy(),
      "/stations": apiProxy(),
      "/sessions": apiProxy(),
      "/customers": apiProxy(),
      "/pricing": apiProxy(),
      "/reports": apiProxy(),
      "/reservations": apiProxy(),
      "/staff": apiProxy(),
      "/audit": apiProxy(),
      "/agent": apiProxy(),
      "/health": apiProxy(),
      "/ready": apiProxy(),
      "/venue": apiProxy(),
      "/time-products": apiProxy(),
      "/play-apps": apiProxy(),
      "/memberships": apiProxy(),
      "/wallet": apiProxy(),
      "/pos": apiProxy(),
      "/covers": apiProxy(),
      "/booking": apiProxy(),
    },
  },
})
