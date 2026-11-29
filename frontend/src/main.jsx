import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import { App } from "./App.jsx"
import { Play } from "./Play.jsx"
import "./styles.css"

const play = window.location.pathname === "/play" || window.location.pathname === "/play/"

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {play ? <Play /> : <App />}
  </StrictMode>,
)
