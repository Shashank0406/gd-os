import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import { App } from "./App.jsx"
import { Book } from "./Book.jsx"
import { Play } from "./Play.jsx"
import "./styles.css"

const path = window.location.pathname
const play = path === "/play" || path === "/play/"
const book = path === "/book" || path === "/book/"

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {play ? <Play /> : book ? <Book /> : <App />}
  </StrictMode>,
)
