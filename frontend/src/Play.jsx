import { useEffect, useState } from "react"

import { api } from "./api.js"
import { playClockLine, runningCharge, runningDue } from "./floorTile.js"
import { pairFromLocation, stationScreen } from "./playState.js"

const TOKEN_KEY = "gd-os-play-token"
const NAME_KEY = "gd-os-play-name"
const PAIR_KEY = "gd-os-play-pair"

function readPair() {
  const fromUrl = pairFromLocation(window.location.search)
  if (fromUrl) {
    localStorage.setItem(PAIR_KEY, JSON.stringify(fromUrl))
    return fromUrl
  }
  try {
    const stored = JSON.parse(localStorage.getItem(PAIR_KEY) || "null")
    if (stored && stored.mac_address && stored.hardware_uuid) {
      return stored
    }
  } catch {
    return null
  }
  return null
}

export function Play() {
  const [pair, setPair] = useState(() => readPair())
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

  function savePair(next) {
    localStorage.setItem(PAIR_KEY, JSON.stringify(next))
    setPair(next)
  }

  function clearPair() {
    localStorage.removeItem(PAIR_KEY)
    setPair(null)
  }

  if (pair) {
    return <StationPlay pair={pair} kiosk={Boolean(pair.kiosk)} onClear={clearPair} />
  }
  if (!token) {
    return <PlayLogin onSuccess={signIn} onPair={savePair} />
  }
  return <AccountPlay token={token} name={name} onSignOut={signOut} onUnauthorized={signOut} />
}

function PlayLogin({ onSuccess, onPair }) {
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [mac, setMac] = useState("")
  const [hardware, setHardware] = useState("")
  const [mode, setMode] = useState("pc")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      if (mode === "pc") {
        await api("/agent/play", { method: "POST", body: { mac_address: mac, hardware_uuid: hardware } })
        onPair({ mac_address: mac, hardware_uuid: hardware })
        return
      }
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
        <div className="choices">
          <button type="button" className={mode === "pc" ? "selected" : ""} onClick={() => setMode("pc")}>
            This PC
          </button>
          <button type="button" className={mode === "account" ? "selected" : ""} onClick={() => setMode("account")}>
            Account
          </button>
        </div>
        {mode === "pc" ? (
          <>
            <label>
              MAC address
              <input value={mac} onChange={(event) => setMac(event.target.value)} autoComplete="off" />
            </label>
            <label>
              Hardware id
              <input value={hardware} onChange={(event) => setHardware(event.target.value)} autoComplete="off" />
            </label>
          </>
        ) : (
          <>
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
          </>
        )}
        {error ? <p className="error">{error}</p> : null}
        <button
          type="submit"
          disabled={busy || (mode === "pc" ? !mac || !hardware : !username || !password)}
        >
          {mode === "pc" ? "Use this PC" : "Sign in"}
        </button>
      </form>
    </main>
  )
}

function StationPlay({ pair, kiosk, onClear }) {
  const [view, setView] = useState(null)
  const [unreachable, setUnreachable] = useState(false)
  const [error, setError] = useState("")

  async function reload() {
    try {
      const next = await api("/agent/play", {
        method: "POST",
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
      })
      setView(next)
      setUnreachable(false)
      setError("")
    } catch (err) {
      setUnreachable(true)
      setError(err.message)
    }
  }

  useEffect(() => {
    reload()
    const timer = setInterval(reload, 3000)
    return () => clearInterval(timer)
  }, [pair.mac_address, pair.hardware_uuid])

  const screen = stationScreen({ view, unreachable })

  return (
    <main className="login play">
      <div className="stack">
        <p className="eyebrow">Gamers District</p>
        <div className="top">
          <h1>Play</h1>
          {kiosk ? null : (
            <button className="secondary" type="button" onClick={onClear}>
              Change PC
            </button>
          )}
        </div>
        {screen.station ? <p className="money">{screen.station}</p> : null}
        {screen.waiting ? <p>Waiting for the cashier.</p> : null}
        {screen.paused ? <p>Paused. Ask the cashier.</p> : null}
        {screen.locked ? <p>This PC is locked. Ask the cashier.</p> : null}
        {screen.session?.player_message ? <p className="money">{screen.session.player_message}</p> : null}
        {screen.session && !screen.paused ? <SessionCard session={screen.session} name={screen.session.holder_name} /> : null}
        {screen.notice ? <p className="error">{screen.notice}</p> : null}
        {!unreachable && error ? <p className="error">{error}</p> : null}
      </div>
    </main>
  )
}

function AccountPlay({ token, name, onSignOut, onUnauthorized }) {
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
        {session ? <SessionCard session={session} /> : null}
        {error ? <p className="error">{error}</p> : null}
      </div>
    </main>
  )
}

function SessionCard({ session, name }) {
  const [nowMs, setNowMs] = useState(() => Date.now())

  useEffect(() => {
    const timer = setInterval(() => setNowMs(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  const balance = runningDue(session, nowMs) || session.balance_rupees
  const billed = runningCharge(session, nowMs) || session.final_amount_rupees

  return (
    <>
      {name ? <p>{name}</p> : null}
      {session.station_code && !name ? <p className="money">{session.station_code}</p> : null}
      <p>
        ₹{session.hourly_rate_rupees} / hour
        {session.package_code ? ` · ${session.package_code}` : ""}
      </p>
      <p>{playClockLine(session, nowMs)}</p>
      <p className="money">₹{balance}</p>
      <p className="takings">
        Due ₹{billed} · Paid ₹{session.amount_paid_rupees || "0.00"}
      </p>
    </>
  )
}
