import { useEffect, useState } from "react"

import { api } from "./api.js"
import { formatRemain, fromApi, headingFor, tilesFor, WARNINGS } from "./playCatalog.js"
import { pairFromLocation } from "./playState.js"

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

  useEffect(() => {
    document.title = "Gamers District"
    document.documentElement.classList.add("play-kiosk")
    document.body.classList.add("play-kiosk")
    return () => {
      document.documentElement.classList.remove("play-kiosk")
      document.body.classList.remove("play-kiosk")
    }
  }, [])

  function savePair(next) {
    localStorage.setItem(PAIR_KEY, JSON.stringify(next))
    setPair(next)
  }

  if (!pair) {
    return <PairGate onPair={savePair} />
  }
  return <StationPlay pair={pair} kiosk={Boolean(pair.kiosk)} />
}

function PairGate({ onPair }) {
  const [mac, setMac] = useState("")
  const [hardware, setHardware] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      await api("/agent/play", { method: "POST", body: { mac_address: mac, hardware_uuid: hardware } })
      onPair({ mac_address: mac, hardware_uuid: hardware })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="client-shell">
      <form className="client-login" onSubmit={submit}>
        <BrandMark />
        <h1>This PC is not paired</h1>
        <label>
          MAC address
          <input value={mac} onChange={(event) => setMac(event.target.value)} autoComplete="off" />
        </label>
        <label>
          Hardware id
          <input value={hardware} onChange={(event) => setHardware(event.target.value)} autoComplete="off" />
        </label>
        {error ? <p className="error">{error}</p> : null}
        <button type="submit" disabled={busy || !mac || !hardware}>
          Continue
        </button>
      </form>
    </main>
  )
}

function StationPlay({ pair, kiosk }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "")
  const [name, setName] = useState(() => sessionStorage.getItem(NAME_KEY) || "")
  const [view, setView] = useState(null)
  const [nav, setNav] = useState("home")
  const [warning, setWarning] = useState("")
  const [seen, setSeen] = useState(() => new Set())
  const [error, setError] = useState("")
  const [catalog, setCatalog] = useState([])

  async function reload() {
    try {
      const next = await api("/agent/play", {
        method: "POST",
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
      })
      setView(next)
      setError("")
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => {
    reload()
    const timer = setInterval(reload, 3000)
    return () => clearInterval(timer)
  }, [pair.mac_address, pair.hardware_uuid])

  useEffect(() => {
    api("/agent/apps")
      .then((rows) => setCatalog(fromApi(rows)))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!kiosk) {
      return
    }
    const enter = () => {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {})
      }
    }
    enter()
    window.addEventListener("click", enter)
    return () => window.removeEventListener("click", enter)
  }, [kiosk])

  useEffect(() => {
    const left = view?.remaining_seconds
    if (!view?.clock_started || left == null) {
      return
    }
    for (const mark of WARNINGS) {
      if (left <= mark && left > 0 && !seen.has(mark)) {
        setSeen(new Set(seen).add(mark))
        setWarning(`${formatRemain(mark)} left`)
        break
      }
    }
    if (left > Math.max(...WARNINGS)) {
      setSeen(new Set())
    }
  }, [view?.remaining_seconds, view?.clock_started])

  function signOut() {
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(NAME_KEY)
    setToken("")
    setName("")
  }

  async function onSignedIn(nextToken, displayName) {
    sessionStorage.setItem(TOKEN_KEY, nextToken)
    sessionStorage.setItem(NAME_KEY, displayName)
    setToken(nextToken)
    setName(displayName)
    try {
      const next = await api("/agent/play/login", {
        method: "POST",
        token: nextToken,
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
      })
      setView(next)
    } catch (err) {
      setError(err.message)
    }
  }

  async function launch(app) {
    if (!token) {
      return
    }
    try {
      const next = await api("/agent/play/launch", {
        method: "POST",
        token,
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid, app },
      })
      setView(next)
    } catch (err) {
      setError(err.message)
    }
  }

  const remaining = view?.remaining_seconds ?? 0
  const loggedIn = Boolean(token) && Boolean(view?.player_logged_in)
  const needsRecharge = loggedIn && remaining <= 0
  const canPlay = loggedIn && remaining > 0
  const tiles = tilesFor(nav, catalog)

  return (
    <main className="client-shell">
      {!loggedIn ? (
        <ClientLogin station={view?.station_code} onSuccess={onSignedIn} error={error} />
      ) : needsRecharge ? (
        <section className="client-login">
          <BrandMark />
          <h1>Recharge</h1>
          <p>{name}, this GD account has no PC time.</p>
          <p>Pay at the desk. This screen unlocks when time is added.</p>
          <button className="secondary" type="button" onClick={signOut}>
            Sign out
          </button>
          <p className="client-station">{view?.station_code || "PC"}</p>
        </section>
      ) : (
        <div className="client-home">
          <aside className="client-nav">
            <BrandMark compact />
            <button type="button" className={nav === "home" ? "selected" : "secondary"} onClick={() => setNav("home")}>
              Home
            </button>
            <button type="button" className={nav === "games" ? "selected" : "secondary"} onClick={() => setNav("games")}>
              Games
            </button>
            <button type="button" className={nav === "apps" ? "selected" : "secondary"} onClick={() => setNav("apps")}>
              Apps
            </button>
          </aside>
          <section className="client-main">
            <header className="client-top">
              <div>
                <p className="eyebrow">{view?.station_code}</p>
                <h1>{headingFor(nav)}</h1>
              </div>
              <div className="client-user">
                <p className="money">{formatRemain(remaining)}</p>
                <p>{name}</p>
                <button className="secondary" type="button" onClick={signOut}>
                  Sign out
                </button>
              </div>
            </header>
            {warning ? <p className="client-warn">{warning} remaining. Recharge at the desk to keep playing.</p> : null}
            {canPlay ? (
              <div className="client-grid">
                {tiles.map((item) => (
                  <button key={item.id} type="button" className="client-tile" onClick={() => launch(item.id)}>
                    <span>{item.name}</span>
                    {item.blurb ? <small>{item.blurb}</small> : null}
                  </button>
                ))}
              </div>
            ) : null}
            {view?.launched_app ? <p className="takings">Starting {view.launched_app}</p> : null}
            {error ? <p className="error">{error}</p> : null}
          </section>
        </div>
      )}
    </main>
  )
}

function BrandMark({ compact = false }) {
  return (
    <div className={compact ? "client-brand compact" : "client-brand"} aria-hidden="true">
      GD
    </div>
  )
}

function ClientLogin({ station, onSuccess, error }) {
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [busy, setBusy] = useState(false)
  const [localError, setLocalError] = useState("")

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setLocalError("")
    try {
      const body = await api("/customers/login", { method: "POST", body: { username, password } })
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setLocalError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="client-login" onSubmit={submit}>
      <BrandMark />
      <p className="client-product">Gamers District</p>
      <h1>Sign in with your GD account</h1>
      <label>
        Username
        <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" />
      </label>
      <label>
        Password
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
      </label>
      {localError || error ? <p className="error">{localError || error}</p> : null}
      <button type="submit" disabled={busy || !username || !password}>
        Sign in
      </button>
      <p className="client-station">{station || "PC"}</p>
    </form>
  )
}

export { formatRemain, tilesFor, WARNINGS }
