import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import { AccountPage } from "./Account.jsx"
import { App } from "./App.jsx"
import { Book } from "./Book.jsx"
import { Play } from "./Play.jsx"
import { VerifyEmail } from "./VerifyEmail.jsx"
import "./styles.css"

const path = window.location.pathname
const play = path === "/play" || path === "/play/"
const book = path === "/book" || path === "/book/"
const verify = path === "/verify-email" || path === "/verify-email/"
const account = path === "/account" || path === "/account/"

createRoot(document.getElementById("root")).render(
  <StrictMode>
    {play ? <Play /> : book ? <Book /> : verify ? <VerifyEmail /> : account ? <AccountPage /> : <App />}
  </StrictMode>,
)
