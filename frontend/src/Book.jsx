import { useEffect, useState } from "react"

import { api } from "./api.js"
import { finishGoogle, GoogleSignIn, useAuthOptions } from "./customerAuth.jsx"

const TOKEN_KEY = "gd-os-book-token"
const NAME_KEY = "gd-os-book-name"

function localInputValue(date = new Date(Date.now() + 60 * 60 * 1000)) {
  const pad = (value) => String(value).padStart(2, "0")
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function Book() {
  const [cafeName, setCafeName] = useState("Gamers District")
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "")
  const [name, setName] = useState(() => sessionStorage.getItem(NAME_KEY) || "")

  useEffect(() => {
    api("/venue")
      .then((venue) => {
        const next = venue.cafe_name || "Gamers District"
        setCafeName(next)
        document.title = `${next} · Book`
      })
      .catch(() => {
        document.title = "Book a station"
      })
  }, [])

  function signedIn(nextToken, displayName) {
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

  return (
    <main className="book-shell">
      <header className="book-head">
        <p className="book-kicker">{cafeName}</p>
        <h1>Book a station</h1>
        <p className="takings">Hold a PC, PS5, or sim on this café Wi-Fi. Walk in with the same GD account to start the hold.</p>
      </header>
      {token ? (
        <BookDesk token={token} name={name} onUnauthorized={signOut} onSignOut={signOut} />
      ) : (
        <BookLogin cafeName={cafeName} onSuccess={signedIn} />
      )}
    </main>
  )
}

function BookLogin({ cafeName, onSuccess }) {
  const options = useAuthOptions()
  const [mode, setMode] = useState("signin")
  const [displayName, setDisplayName] = useState("")
  const [mobile, setMobile] = useState("")
  const [email, setEmail] = useState("")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [googleToken, setGoogleToken] = useState("")
  const registering = mode === "register"
  const ready = registering
    ? Boolean(displayName.trim() && mobile.trim() && email.trim() && username.trim() && password)
    : Boolean(username.trim() && password)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    setNotice("")
    try {
      const path = registering ? "/customers/register" : "/customers/login"
      const payload = registering
        ? { username, password, display_name: displayName, mobile, email }
        : { username, password }
      const body = await api(path, { method: "POST", body: payload })
      if (body.needs_verification) {
        setNotice(`Check ${body.email} for a verification link, then sign in.`)
        setMode("signin")
        return
      }
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function onGoogle(idToken, nextMobile) {
    setBusy(true)
    setError("")
    try {
      const body = await finishGoogle(idToken, nextMobile)
      if (body.needs_mobile) {
        setGoogleToken(idToken)
        setMode("google-mobile")
        return
      }
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  if (mode === "google-mobile") {
    return (
      <form
        className="book-card"
        onSubmit={(event) => {
          event.preventDefault()
          onGoogle(googleToken, mobile)
        }}
      >
        <h2>Finish Google sign-in</h2>
        <label>
          Mobile
          <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" />
        </label>
        {error ? <p className="error">{error}</p> : null}
        <button type="submit" disabled={busy || !mobile.trim()}>
          Continue
        </button>
      </form>
    )
  }

  return (
    <form className="book-card" onSubmit={submit}>
      <h2>{registering ? "Create account" : "Log in"}</h2>
      <p className="takings">{registering ? `Create a GD account for ${cafeName}.` : "Use your username or email to book."}</p>
      {registering ? (
        <>
          <label>
            Name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" />
          </label>
          <label>
            Email
            <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </label>
          <label>
            Mobile
            <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" />
          </label>
        </>
      ) : null}
      <label>
        Username or email
        <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" />
      </label>
      <label>
        Password
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={registering ? "new-password" : "current-password"} />
      </label>
      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="takings">{notice}</p> : null}
      <button type="submit" disabled={busy || !ready}>
        {registering ? "Create account" : "Log in"}
      </button>
      {!registering ? <GoogleSignIn clientId={options.google_client_id} onCredential={onGoogle} onError={setError} /> : null}
      <button type="button" className="secondary" onClick={() => setMode(registering ? "signin" : "register")}>
        {registering ? "I already have an account" : "Create a GD account"}
      </button>
    </form>
  )
}

function BookDesk({ token, name, onUnauthorized, onSignOut }) {
  const [stations, setStations] = useState([])
  const [holds, setHolds] = useState([])
  const [station, setStation] = useState("")
  const [starts, setStarts] = useState(() => localInputValue())
  const [hours, setHours] = useState("1")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  async function reload() {
    try {
      const [nextStations, nextHolds] = await Promise.all([
        api("/booking/stations", { token }),
        api("/booking/mine", { token }),
      ])
      setStations(nextStations)
      setHolds(nextHolds)
      setStation((current) => current || (nextStations[0] ? nextStations[0].code : ""))
      setError("")
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  useEffect(() => {
    reload()
  }, [token])

  async function book(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    setNotice("")
    try {
      const booked = await api("/booking", {
        method: "POST",
        token,
        body: {
          station_code: station,
          starts_at: new Date(starts).toISOString(),
          duration_seconds: Math.round(Number(hours) * 3600),
        },
      })
      setNotice(`${booked.station_code} is held for you from ${booked.starts_at_local.slice(11, 16)}.`)
      await reload()
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
      } else {
        setError(err.message)
      }
    } finally {
      setBusy(false)
    }
  }

  async function cancel(id) {
    setBusy(true)
    setError("")
    try {
      await api(`/booking/${id}/cancel`, { method: "POST", token })
      setNotice("Hold cancelled.")
      await reload()
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
      } else {
        setError(err.message)
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="book-grid">
      <form className="book-card" onSubmit={book}>
        <h2>Hi {name}</h2>
        <label>
          Station
          <select value={station} onChange={(event) => setStation(event.target.value)}>
            {stations.map((item) => (
              <option key={item.code} value={item.code}>
                {item.code} · {item.display_name} · {item.status.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Starts
          <input type="datetime-local" value={starts} onChange={(event) => setStarts(event.target.value)} />
        </label>
        <label>
          Hours
          <input type="number" min="0.5" max="12" step="0.5" value={hours} onChange={(event) => setHours(event.target.value)} />
        </label>
        {error ? <p className="error">{error}</p> : null}
        {notice ? <p className="takings">{notice}</p> : null}
        <button type="submit" disabled={busy || !station}>
          Hold station
        </button>
        <button type="button" className="secondary" onClick={onSignOut}>
          Sign out
        </button>
      </form>
      <div className="book-card">
        <h2>Your holds</h2>
        {holds.length === 0 ? <p className="takings">No upcoming holds on this account.</p> : null}
        {holds.map((item) => (
          <div className="hold-row" key={item.id}>
            <p className="takings">
              {item.station_code} · {item.starts_at_local.slice(11, 16)}–{item.ends_at_local.slice(11, 16)}
            </p>
            <button type="button" className="secondary" disabled={busy} onClick={() => cancel(item.id)}>
              Cancel
            </button>
          </div>
        ))}
      </div>
    </section>
  )
}
