import { useEffect, useState } from "react"

import { api } from "./api.js"
import { continueTile, formatClock, formatRemain, fromApi, hudLines, nextTimeWarning, recentTiles, savePath, tileNote, tilesFor, WARNINGS } from "./playCatalog.js"
import { pairFromLocation } from "./playState.js"
import "./play.css"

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
    <main className="client-shell leap-shell">
      <form className="leap-auth" onSubmit={submit}>
        <AuthBrand />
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
        <button className="leap-go" type="submit" disabled={busy || !mac || !hardware}>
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
    setNav("home")
    setError("")
  }

  async function onSignedIn(nextToken, displayName) {
    sessionStorage.setItem(TOKEN_KEY, nextToken)
    sessionStorage.setItem(NAME_KEY, displayName)
    setToken(nextToken)
    setName(displayName)
    setNav("home")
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
  const recent = recentTiles(catalog, view?.recent_codes)
  const station = view?.station_code || "PC"

  return (
    <main className="client-shell leap-shell">
      {!loggedIn ? (
        <ClientLogin station={view?.station_code} onSuccess={onSignedIn} error={error} />
      ) : (
        <div className="leap-client">
          <header className="leap-top">
            <AuthBrand compact />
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
                  {item.label}
                </button>
              ))}
            </nav>
            <div className="leap-user">
              <div>
                <strong>{formatRemain(remaining)}</strong>
                <small>{name}</small>
              </div>
              <button className="leap-signout" type="button" onClick={signOut}>
                Sign out
              </button>
            </div>
          </header>
          {warning ? <p className="leap-warn">{warning}</p> : null}
          {needsRecharge ? (
            <section className="leap-recharge">
              <h1>Recharge</h1>
              <p>{name}, this GD account has no PC time.</p>
              <p>Pay at the desk. This screen unlocks when time is added.</p>
              {hudLines(view).map((line) => (
                <p key={line}>{line}</p>
              ))}
            </section>
          ) : null}
          {canPlay && nav === "home" ? (
            <HomeBoard
              station={station}
              name={name}
              remaining={remaining}
              view={view}
              games={games}
              apps={apps}
              recent={recent}
              onLaunch={launch}
              onAllGames={() => {
                setNav("games")
                setQuery("")
              }}
            />
          ) : null}
          {canPlay && nav !== "home" ? (
            <Library
              nav={nav}
              query={query}
              onQuery={setQuery}
              tiles={tiles}
              apps={apps}
              onLaunch={launch}
            />
          ) : null}
          {view?.launched_app ? <p className="leap-starting">Starting {view.launched_app}</p> : null}
          {canPlay && view?.launched_app ? (
            <CloudSave
              token={token}
              game={catalog.find((item) => item.id === view.launched_app)}
              onChanged={reload}
            />
          ) : null}
          {error ? <p className="error leap-error">{error}</p> : null}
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

function HomeBoard({ station, name, remaining, view, games, apps, recent = [], onLaunch, onAllGames }) {
  const featured = continueTile(games, recent)
  const posters = (recent.length ? recent : games).slice(0, 6)
  return (
    <section className="leap-home" style={{ "--hero": coverFor(featured || games[0] || apps[0] || { id: "gd" }) }}>
      <div className="leap-home-main">
        <div className="leap-recents">
          {posters.map((item) => (
            <Poster key={item.id} item={item} onLaunch={onLaunch} compact />
          ))}
          <button type="button" className="leap-all" onClick={onAllGames}>
            All games
          </button>
        </div>
        {featured ? (
          <div className="leap-feature">
            <p>{recent.some((item) => item.id === featured.id) ? "Continue" : "Play"}</p>
            <h1>{featured.name}</h1>
            <button className="leap-go" type="button" onClick={() => onLaunch(featured)} disabled={featured.installed === false}>
              Play now!
            </button>
          </div>
        ) : (
          <div className="leap-feature">
            <h1>Home</h1>
          </div>
        )}
      </div>
      <aside className="leap-side">
        <div className="leap-welcome">
          <p>Welcome to</p>
          <strong>Gamers District</strong>
          <small>{name}</small>
          <span>{station}</span>
        </div>
        <div className="leap-time-card">
          <strong>{formatClock(remaining)}</strong>
          <p>PC time left</p>
          {hudLines(view).map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>
        <div className="leap-launchers">
          <h2>Apps</h2>
          <div>
            {apps.map((item) => (
              <button key={item.id} type="button" onClick={() => onLaunch(item)} disabled={item.installed === false}>
                {item.name}
              </button>
            ))}
          </div>
        </div>
      </aside>
    </section>
  )
}

function Library({ nav, query, onQuery, tiles, apps, onLaunch }) {
  const genres = [...new Set(tiles.map((item) => item.genre).filter(Boolean))]
  const [genre, setGenre] = useState("")
  useEffect(() => {
    setGenre("")
  }, [nav])
  const shown = genre ? tiles.filter((item) => item.genre === genre) : tiles
  return (
    <section className="leap-library">
      <aside>
        <p>Browse</p>
        <button type="button" className={!genre ? "active" : ""} onClick={() => setGenre("")}>
          All
        </button>
        {genres.map((item) => (
          <button key={item} type="button" className={genre === item ? "active" : ""} onClick={() => setGenre(item)}>
            {item}
          </button>
        ))}
      </aside>
      <div>
        <h1>{nav === "apps" ? "Apps" : `Discover ${shown.length} games available`}</h1>
        <label className="leap-search">
          Search {nav === "apps" ? "apps" : "games"}
          <input value={query} onChange={(event) => onQuery(event.target.value)} placeholder={nav === "apps" ? "Search app" : "Search game"} />
        </label>
        {nav === "games" ? (
          <div className="leap-own">
            <h2>Access your own games</h2>
            <div>
              {apps.map((item) => (
                <button key={item.id} type="button" onClick={() => onLaunch(item)} disabled={item.installed === false}>
                  <strong>{item.name}</strong>
                  <small>{item.blurb}</small>
                </button>
              ))}
            </div>
          </div>
        ) : null}
        {shown.length ? (
          <div className="leap-grid">
            {shown.map((item) => (
              <Poster key={item.id} item={item} onLaunch={onLaunch} />
            ))}
          </div>
        ) : (
          <p className="leap-empty">Nothing matches that search.</p>
        )}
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

function Poster({ item, onLaunch, compact = false }) {
  return (
    <button
      type="button"
      className={compact ? "leap-poster compact" : "leap-poster"}
      style={{ "--cover": coverFor(item) }}
      onClick={() => onLaunch(item)}
      disabled={item.installed === false}
    >
      <span aria-hidden="true">{item.name.slice(0, 1)}</span>
      <strong>{item.name}</strong>
      {compact ? null : <small>{item.genre || item.blurb || tileNote(item)}</small>}
    </button>
  )
}

function coverFor(item) {
  const id = item?.id || ""
  if (typeof item?.cover === "string" && /^#[0-9a-fA-F]{6}$/.test(item.cover)) {
    return item.cover
  }
  const hues = ["#1d4ed8", "#7c3aed", "#0f766e", "#b45309", "#be123c", "#0369a1", "#4338ca"]
  const index = [...id].reduce((sum, char) => sum + char.charCodeAt(0), 0) % hues.length
  return hues[index]
}

function AuthBrand({ compact = false }) {
  return (
    <div className={compact ? "leap-brand compact" : "leap-brand"}>
      <span>GD</span>
      {compact ? null : <strong>Gamers District</strong>}
    </div>
  )
}

function ClientLogin({ station, onSuccess, error }) {
  const [mode, setMode] = useState("signin")
  const [displayName, setDisplayName] = useState("")
  const [mobile, setMobile] = useState("")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [localError, setLocalError] = useState("")
  const creating = mode === "create"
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

  if (creating) {
    return (
      <section className="leap-auth">
        <AuthBrand />
        <h1>Create account</h1>
        <p>Create a GD account on this PC.</p>
        <button className="leap-choice" type="button" onClick={() => switchMode("register")}>
          Register manually
        </button>
        <p className="leap-switch">
          Already have an account?{" "}
          <button type="button" onClick={() => switchMode("signin")}>
            Log in
          </button>
        </p>
        <p className="client-station">{station || "PC"}</p>
      </section>
    )
  }

  return (
    <form className="leap-auth" onSubmit={submit}>
      <AuthBrand />
      <h1>{registering ? "Register manually" : "Log in with your GD account"}</h1>
      <p>{registering ? "Enter your details to create this GD account." : "No account yet? Create one with GD."}</p>
      {registering ? (
        <>
          <label>
            Name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" placeholder="Name" />
          </label>
          <label>
            Mobile
            <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" placeholder="Mobile" />
          </label>
        </>
      ) : null}
      <label>
        Username
        <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" placeholder="Username" />
      </label>
      <label className="leap-password">
        Password
        <input
          type={showPassword ? "text" : "password"}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete={registering ? "new-password" : "current-password"}
          placeholder="Password"
        />
        <button type="button" onClick={() => setShowPassword((open) => !open)}>
          {showPassword ? "Hide" : "Show"}
        </button>
      </label>
      {localError || error ? <p className="error">{localError || error}</p> : null}
      <button className="leap-go" type="submit" disabled={busy || !ready}>
        {registering ? "Create account" : "Log in"}
      </button>
      {registering ? (
        <p className="leap-switch">
          Already have an account?{" "}
          <button type="button" onClick={() => switchMode("signin")}>
            Log in
          </button>
        </p>
      ) : (
        <p className="leap-switch">
          Don't have an account yet?{" "}
          <button type="button" onClick={() => switchMode("create")}>
            Create account
          </button>
        </p>
      )}
      <p className="client-station">{station || "PC"}</p>
    </form>
  )
}

export { formatClock, formatRemain, tilesFor, WARNINGS }
