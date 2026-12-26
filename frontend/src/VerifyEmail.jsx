import { useEffect, useState } from "react"

import { api } from "./api.js"

export function VerifyEmail() {
  const [status, setStatus] = useState("Checking the verification link…")
  const [error, setError] = useState("")

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token") || ""
    if (!token) {
      setError("That verification link is missing.")
      setStatus("")
      return
    }
    api("/customers/verify-email", { method: "POST", body: { token } })
      .then(() => {
        setStatus("Email verified. You can sign in with this GD account.")
      })
      .catch((err) => {
        setStatus("")
        setError(err.message)
      })
  }, [])

  return (
    <main className="book-shell">
      <section className="book-card">
        <h1>Verify email</h1>
        {status ? <p className="takings">{status}</p> : null}
        {error ? <p className="error">{error}</p> : null}
        <p className="takings">
          <a href="/play">Play</a>
          {" · "}
          <a href="/book">Book</a>
        </p>
      </section>
    </main>
  )
}
