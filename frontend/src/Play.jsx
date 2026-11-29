import { useEffect, useState } from "react"

import { api } from "./api.js"

const TOKEN_KEY = "gd-os-play-token"
const NAME_KEY = "gd-os-play-name"

export function Play() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "")
  const [name, setName] = useState(() => sessionStorage.getItem(NAME_KEY) || "")

  useEffect(() => {
    document.title = "GD OS Play"
  }, [])

  function signIn(nextToken, displayName) {
    sessionStorage.setItem(TOKEN_KEY, nextToken)
    sessionStorage.setItem(NAME_KEY, displayName)
    setToken(nextToken)
    setName(displayName)
  }

  function signOut() {
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(NAME_KEY)
    setToken("")
    setName("")
  }

  if (!token) {
    return <PlayLogin onSuccess={signIn} />
  }
  return <PlaySession token={token} name={name} onSignOut={signOut} onUnauthorized={signOut} />
}

function PlayLogin({ onSuccess }) {
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      const body = await api("/customers/login", { method: "POST", body: { username, password } })
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <form onSubmit={submit}>
        <p className="eyebrow">Gamers District</p>
        <h1>Play</h1>
        <label>
          Username
          <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
          />
        </label>
        {error ? <p className="error">{error}</p> : null}
        <button type="submit" disabled={busy || !username || !password}>
          Sign in
        </button>
      </form>
    </main>
  )
}

function PlaySession({ token, name, onSignOut, onUnauthorized }) {
  const [session, setSession] = useState(null)
  const [missing, setMissing] = useState(false)
  const [error, setError] = useState("")

  async function reload() {
    try {
      const next = await api("/sessions/mine", { token })
      setSession(next)
      setMissing(false)
      setError("")
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      if (err.status === 404) {
        setSession(null)
        setMissing(true)
        setError("")
        return
      }
      setError(err.message)
    }
  }

  useEffect(() => {
    reload()
    const timer = setInterval(reload, 5000)
    return () => clearInterval(timer)
  }, [token])

  return (
    <main className="login play">
      <div className="stack">
        <p className="eyebrow">Gamers District</p>
        <div className="top">
          <h1>Play</h1>
          <button className="secondary" type="button" onClick={onSignOut}>
            Sign out
          </button>
        </div>
        <p className="takings">{name}</p>
        {missing ? <p>Ask the cashier to start a session.</p> : null}
        {session ? (
          <>
            <p className="money">{session.station_code}</p>
            <p>
              ₹{session.hourly_rate_rupees} / hour
              {session.package_code ? ` · ${session.package_code}` : ""}
            </p>
            {session.remaining_seconds != null ? <p>Time left {formatSeconds(session.remaining_seconds)}</p> : <p>Pay at the end</p>}
            <p className="money">₹{session.balance_rupees}</p>
            <p className="takings">
              Due ₹{session.final_amount_rupees} · Paid ₹{session.amount_paid_rupees}
            </p>
          </>
        ) : null}
        {error ? <p className="error">{error}</p> : null}
      </div>
    </main>
  )
}

function formatSeconds(seconds) {
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const rest = seconds % 60
  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }
  return `${minutes}m ${String(rest).padStart(2, "0")}s`
}
