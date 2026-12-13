import { useEffect, useState } from "react"

import { api } from "./api.js"
import { continueTile, formatClock, formatRemain, fromApi, headingFor, hudLines, nextTimeWarning, recentTiles, savePath, tileNote, tilesFor, WARNINGS } from "./playCatalog.js"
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
  const [query, setQuery] = useState("")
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
    const next = nextTimeWarning(view?.remaining_seconds, Boolean(view?.clock_started), seen)
    setSeen(new Set(next.seen))
    if (next.replace) {
      setWarning(next.text)
    }
  }, [view?.remaining_seconds, view?.clock_started])

  async function signOut() {
    if (token) {
      try {
        const next = await api("/agent/play/logout", {
          method: "POST",
          token,
          body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
        })
        setView(next)
      } catch (err) {
        setError(err.message)
        return
      }
    }
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(NAME_KEY)
    setToken("")
    setName("")
    setError("")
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

  async function launch(item) {
    const app = typeof item === "string" ? item : item.id
    if (!token) {
      return
    }
    if (item && item.installed === false) {
      setError(`${item.name} is not installed on this PC.`)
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
  const tiles = tilesFor(nav, catalog, nav === "home" ? "" : query)
  const games = tilesFor("games", catalog)
  const apps = tilesFor("apps", catalog)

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
          {hudLines(view).map((line) => (
            <p key={line}>{line}</p>
          ))}
          <button className="secondary" type="button" onClick={signOut}>
            Sign out
          </button>
          <p className="client-station">{view?.station_code || "PC"}</p>
        </section>
      ) : (
        <div className="leap">
          <aside className="leap-rail">
            <BrandMark compact />
            <nav>
              {NAV.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={nav === item.id ? "active" : ""}
                  onClick={() => {
                    setNav(item.id)
                    setQuery("")
                  }}
                >
                  <RailIcon name={item.id} />
                  {item.label}
                </button>
              ))}
            </nav>
            <p className="leap-rail-station">{view?.station_code || "PC"}</p>
          </aside>
          <section className="leap-stage">
            <header className="leap-bar">
              <h1>{headingFor(nav)}</h1>
              <div className="leap-account">
                <div>
                  <p className="leap-clock">{formatClock(remaining)}</p>
                  <p className="leap-hud-label">PC time</p>
                </div>
                <div className="leap-hud">
                  <p>{name}</p>
                  {hudLines(view).map((line) => (
                    <p key={line}>{line}</p>
                  ))}
                </div>
                <button className="secondary" type="button" onClick={signOut}>
                  Sign out
                </button>
              </div>
            </header>
            {warning ? <p className="client-warn">{warning}</p> : null}
            {canPlay && nav === "home" ? (
              <HomeBoard
                games={games}
                apps={apps}
                recent={recentTiles(catalog, view?.recent_codes)}
                onLaunch={launch}
              />
            ) : null}
            {canPlay && nav !== "home" ? (
              <>
                <label className="leap-search">
                  Search {headingFor(nav).toLowerCase()}
                  <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={`Find a ${nav === "apps" ? "app" : "game"}`} />
                </label>
                {tiles.length ? (
                  <div className="leap-grid">
                    {tiles.map((item) => (
                      <Poster key={item.id} item={item} onLaunch={launch} />
                    ))}
                  </div>
                ) : (
                  <p className="leap-empty">Nothing matches that search.</p>
                )}
              </>
            ) : null}
            {view?.launched_app ? <p className="takings">Starting {view.launched_app}</p> : null}
            {canPlay && view?.launched_app ? (
              <CloudSave
                token={token}
                game={catalog.find((item) => item.id === view.launched_app)}
                onChanged={reload}
              />
            ) : null}
            {error ? <p className="error">{error}</p> : null}
          </section>
        </div>
      )}
    </main>
  )
}

const NAV = [
  { id: "home", label: "Home" },
  { id: "games", label: "Games" },
  { id: "apps", label: "Apps" },
]

function HomeBoard({ games, apps, recent = [], onLaunch }) {
  const featured = continueTile(games, recent)
  const label = recent.some((item) => item.id === featured?.id) ? "Continue" : "Play"
  return (
    <div className="leap-home">
      {featured ? (
        <button type="button" className="leap-hero" style={{ "--cover": coverFor(featured) }} onClick={() => onLaunch(featured)} disabled={featured.installed === false}>
          <PosterFace item={featured} hero />
          <span>
            <small>{label}</small>
            <strong>{featured.name}</strong>
          </span>
        </button>
      ) : null}
      <Shelf title="Recently" items={recent} onLaunch={onLaunch} />
      <Shelf title="Apps" items={apps} onLaunch={onLaunch} />
      <Shelf title="Games" items={games} onLaunch={onLaunch} />
    </div>
  )
}

function Shelf({ title, items, onLaunch }) {
  if (!items.length) {
    return null
  }
  return (
    <section>
      <h2>{title}</h2>
      <div className="leap-row">
        {items.map((item) => (
          <Poster key={item.id} item={item} onLaunch={onLaunch} />
        ))}
      </div>
    </section>
  )
}

function CloudSave({ token, game, onChanged }) {
  const folders = game?.saveFolders || []
  const [files, setFiles] = useState([])
  const [picked, setPicked] = useState(null)
  const [note, setNote] = useState("")
  const [localError, setLocalError] = useState("")
  const [busy, setBusy] = useState(false)

  async function refresh() {
    if (!game || !folders.length) {
      setFiles([])
      return
    }
    const rows = await api(`/agent/saves?game_code=${encodeURIComponent(game.id)}`, { token })
    setFiles(rows || [])
  }

  useEffect(() => {
    refresh().catch((err) => setLocalError(err.message))
  }, [token, game?.id])

  if (!game || !folders.length) {
    return null
  }

  async function storeBytes(relative, bytes) {
    if (!relative) {
      setLocalError("That save path is not allowed.")
      return
    }
    setBusy(true)
    setLocalError("")
    try {
      let binary = ""
      bytes.forEach((byte) => {
        binary += String.fromCharCode(byte)
      })
      await api("/agent/saves", {
        method: "POST",
        token,
        body: { game_code: game.id, relative_path: relative, content_base64: btoa(binary) },
      })
      await refresh()
      await onChanged()
    } catch (err) {
      setLocalError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function store() {
    if (!picked) {
      return
    }
    const relative = savePath(folders[0], picked.name)
    const bytes = new Uint8Array(await picked.arrayBuffer())
    await storeBytes(relative, bytes)
    setPicked(null)
  }

  async function storeNote() {
    const relative = savePath(folders[0], "slot.txt")
    await storeBytes(relative, new TextEncoder().encode(note))
    setNote("")
  }

  async function load(path) {
    setLocalError("")
    const response = await fetch(
      `/agent/saves/file?game_code=${encodeURIComponent(game.id)}&relative_path=${encodeURIComponent(path)}`,
      { headers: { Authorization: `Bearer ${token}` } },
    )
    if (!response.ok) {
      setLocalError("Save file not found")
      return
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = path.split("/").pop()
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <section className="leap-save">
      <h2>Cloud save · {game.name}</h2>
      <p>Stored on this GD account, in {folders.join(", ")}.</p>
      {files.map((file) => (
        <p key={file.relative_path}>
          {file.relative_path}
          <button type="button" className="secondary" onClick={() => load(file.relative_path)}>
            Load
          </button>
        </p>
      ))}
      <label>
        Slot note
        <input value={note} onChange={(event) => setNote(event.target.value)} />
      </label>
      <button type="button" disabled={busy || !note.trim()} onClick={storeNote}>
        Save note
      </button>
      <label>
        File
        <input type="file" onChange={(event) => setPicked(event.target.files?.[0] || null)} />
      </label>
      <button type="button" disabled={busy || !picked} onClick={store}>
        Save file
      </button>
      {localError ? <p className="error">{localError}</p> : null}
    </section>
  )
}

function Poster({ item, onLaunch }) {
  return (
    <button type="button" className="leap-card" onClick={() => onLaunch(item)} disabled={item.installed === false}>
      <PosterFace item={item} />
      <strong>{item.name}</strong>
      {item.genre ? <small>{item.genre}</small> : null}
      {item.blurb ? <small>{item.blurb}</small> : null}
      <small>{tileNote(item)}</small>
    </button>
  )
}

function PosterFace({ item, hero = false }) {
  return (
    <span className={hero ? "leap-face hero" : "leap-face"} style={{ "--cover": coverFor(item) }} aria-hidden="true">
      {item.name.slice(0, 1)}
    </span>
  )
}

function coverFor(item) {
  const id = item.id || ""
  if (typeof item.cover === "string" && /^#[0-9a-fA-F]{6}$/.test(item.cover)) {
    return item.cover
  }
  const hues = ["#1d4ed8", "#7c3aed", "#0f766e", "#b45309", "#be123c", "#0369a1"]
  const index = [...id].reduce((sum, char) => sum + char.charCodeAt(0), 0) % hues.length
  return hues[index]
}

function RailIcon({ name }) {
  const paths = {
    home: "M4 11.5 12 5l8 6.5V20a1 1 0 0 1-1 1h-5v-6H10v6H5a1 1 0 0 1-1-1z",
    games: "M7 8h10a4 4 0 0 1 4 4v1a4 4 0 0 1-4 4h-1l-2 2h-4l-2-2H7a4 4 0 0 1-4-4v-1a4 4 0 0 1 4-4zm0 3v2H5v2h2v2h2v-2h2v-2H9v-2zm8.5 1.2a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4zm2.6 2.2a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z",
    apps: "M5 5h6v6H5zm8 0h6v6h-6zM5 13h6v6H5zm8 0h6v6h-6z",
  }
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={paths[name]} fill="currentColor" />
    </svg>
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
  const [mode, setMode] = useState("signin")
  const [displayName, setDisplayName] = useState("")
  const [mobile, setMobile] = useState("")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [busy, setBusy] = useState(false)
  const [localError, setLocalError] = useState("")
  const registering = mode === "register"
  const ready = registering
    ? Boolean(displayName.trim() && mobile.trim() && username.trim() && password)
    : Boolean(username.trim() && password)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setLocalError("")
    try {
      const path = registering ? "/customers/register" : "/customers/login"
      const payload = registering
        ? { username, password, display_name: displayName, mobile }
        : { username, password }
      const body = await api(path, { method: "POST", body: payload })
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setLocalError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function switchMode(next) {
    setMode(next)
    setLocalError("")
  }

  return (
    <form className="client-login" onSubmit={submit}>
      <BrandMark />
      <p className="client-product">Gamers District</p>
      <h1>{registering ? "Create your GD account" : "Sign in with your GD account"}</h1>
      {registering ? null : <p>No account yet? Create one with GD.</p>}
      {registering ? (
        <>
          <label>
            Name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" />
          </label>
          <label>
            Mobile
            <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" />
          </label>
        </>
      ) : null}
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
          autoComplete={registering ? "new-password" : "current-password"}
        />
      </label>
      {localError || error ? <p className="error">{localError || error}</p> : null}
      <button type="submit" disabled={busy || !ready}>
        {registering ? "Create account" : "Sign in"}
      </button>
      {registering ? (
        <button className="secondary" type="button" onClick={() => switchMode("signin")}>
          I already have an account
        </button>
      ) : (
        <button className="secondary" type="button" onClick={() => switchMode("register")}>
          Create account
        </button>
      )}
      <p className="client-station">{station || "PC"}</p>
    </form>
  )
}

export { formatClock, formatRemain, tilesFor, WARNINGS }
