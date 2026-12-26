import { useEffect, useRef, useState } from "react"

import { api } from "./api.js"
import {
  continueTile,
  coverArt,
  filterKeys,
  formatClock,
  formatRemain,
  fromApi,
  hudLines,
  isTitle,
  launcherKey,
  nextTimeWarning,
  recentTiles,
  remainingNow,
  savePath,
  TEMP_TILE_VIDEO,
  tileNote,
  tilesFor,
  WARNINGS,
} from "./playCatalog.js"
import { pairFromLocation } from "./playState.js"
import { finishGoogle, GoogleSignIn, useAuthOptions } from "./customerAuth.jsx"
import { AccountBoard } from "./Account.jsx"
import "./play.css"

const TOKEN_KEY = "gd-os-play-token"
const NAME_KEY = "gd-os-play-name"
const PAIR_KEY = "gd-os-play-pair"
const WELCOME_KEY = "gd-os-play-welcome"
const CLIENT_VERSION = "0.83.0"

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
  const [cafeName, setCafeName] = useState("Gamers District")

  useEffect(() => {
    api("/venue")
      .then((venue) => {
        const name = venue.cafe_name || "Gamers District"
        setCafeName(name)
        document.title = name
      })
      .catch(() => {
        document.title = "Gamers District"
      })
    document.documentElement.classList.add("play-kiosk")
    document.body.classList.add("play-kiosk")
    return () => {
      document.documentElement.classList.remove("play-kiosk")
      document.body.classList.remove("play-kiosk")
    }
  }, [])

  useEffect(() => {
    document.title = cafeName
  }, [cafeName])

  function savePair(next) {
    localStorage.setItem(PAIR_KEY, JSON.stringify(next))
    setPair(next)
  }

  if (!pair) {
    return <PairGate onPair={savePair} cafeName={cafeName} />
  }
  return <StationPlay pair={pair} kiosk={Boolean(pair.kiosk)} cafeName={cafeName} />
}

function PairGate({ onPair, cafeName }) {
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
    <main className="client-shell leap-shell logged-out">
      <LoginBackdrop />
      <LoginStage station="" cafeName={cafeName}>
        <form className="leap-auth" onSubmit={submit}>
          <AuthBrand cafeName={cafeName} />
          <h1>This PC is not paired</h1>
          <p>Enter the MAC address and hardware id from Office.</p>
          <label>
            MAC address
            <input value={mac} onChange={(event) => setMac(event.target.value)} autoComplete="off" placeholder="MAC address" />
          </label>
          <label>
            Hardware id
            <input value={hardware} onChange={(event) => setHardware(event.target.value)} autoComplete="off" placeholder="Hardware id" />
          </label>
          {error ? <p className="error">{error}</p> : null}
          <button className="leap-go" type="submit" disabled={busy || !mac || !hardware}>
            Continue
          </button>
        </form>
      </LoginStage>
    </main>
  )
}

function StationPlay({ pair, kiosk, cafeName }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "")
  const [name, setName] = useState(() => sessionStorage.getItem(NAME_KEY) || "")
  const [view, setView] = useState(null)
  const [receivedAt, setReceivedAt] = useState(() => Date.now())
  const [now, setNow] = useState(() => Date.now())
  const [nav, setNav] = useState("home")
  const [query, setQuery] = useState("")
  const [menu, setMenu] = useState(false)
  const [panel, setPanel] = useState("")
  const [welcome, setWelcome] = useState(() => sessionStorage.getItem(WELCOME_KEY) === "1")
  const [muted, setMuted] = useState(true)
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
      setReceivedAt(Date.now())
      setError("")
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => {
    reload()
    const timer = setInterval(reload, 3000)
    const clock = setInterval(() => setNow(Date.now()), 1000)
    return () => {
      clearInterval(timer)
      clearInterval(clock)
    }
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

  const remaining = remainingNow(view, receivedAt, now)

  useEffect(() => {
    const next = nextTimeWarning(remaining, Boolean(view?.clock_started), seen)
    setSeen(new Set(next.seen))
    if (next.replace) {
      setWarning(next.text)
    }
  }, [remaining, view?.clock_started])

  async function signOut() {
    if (token) {
      try {
        const next = await api("/agent/play/logout", {
          method: "POST",
          token,
          body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
        })
        setView(next)
        setReceivedAt(Date.now())
      } catch (err) {
        setError(err.message)
        return
      }
    }
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(NAME_KEY)
    sessionStorage.removeItem(WELCOME_KEY)
    setToken("")
    setName("")
    setNav("home")
    setQuery("")
    setMenu(false)
    setPanel("")
    setWelcome(false)
    setError("")
  }

  async function onSignedIn(nextToken, displayName) {
    const unlocking = Boolean(view?.player_locked)
    sessionStorage.setItem(TOKEN_KEY, nextToken)
    sessionStorage.setItem(NAME_KEY, displayName)
    if (!unlocking) {
      sessionStorage.setItem(WELCOME_KEY, "1")
    }
    setToken(nextToken)
    setName(displayName)
    setNav("home")
    setWelcome(!unlocking)
    setPanel("")
    try {
      const next = await api(unlocking ? "/agent/play/unlock" : "/agent/play/login", {
        method: "POST",
        token: nextToken,
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
      })
      setView(next)
      setReceivedAt(Date.now())
    } catch (err) {
      setError(err.message)
    }
  }

  async function lockPc() {
    if (!token) {
      return
    }
    try {
      const next = await api("/agent/play/lock", {
        method: "POST",
        token,
        body: { mac_address: pair.mac_address, hardware_uuid: pair.hardware_uuid },
      })
      sessionStorage.removeItem(TOKEN_KEY)
      sessionStorage.removeItem(WELCOME_KEY)
      setToken("")
      setView(next)
      setReceivedAt(Date.now())
      setMenu(false)
      setPanel("")
      setWelcome(false)
      setError("")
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
      setReceivedAt(Date.now())
    } catch (err) {
      setError(err.message)
    }
  }

  const playerLocked = Boolean(view?.player_locked)
  const loggedIn = Boolean(token) && Boolean(view?.player_logged_in) && !playerLocked
  const needsRecharge = loggedIn && remaining <= 0
  const canPlay = loggedIn && remaining > 0
  const games = tilesFor("games", catalog)
  const apps = tilesFor("apps", catalog)
  const recent = recentTiles(catalog, view?.recent_codes)
  const station = view?.station_code || "PC"
  const wallet = view?.wallet_balance_rupees
  const alerts = [
    warning,
    view?.paused ? "Paused. The desk stopped this session clock." : "",
    view?.screen_locked ? "Floor lock. Ask the desk to unlock this PC." : "",
    view?.player_message || "",
    view?.just_play_message || "",
  ].filter(Boolean)

  function closeChrome() {
    setMenu(false)
    setPanel("")
  }

  function dismissWelcome() {
    sessionStorage.removeItem(WELCOME_KEY)
    setWelcome(false)
  }

  if (playerLocked) {
    return (
      <main className="client-shell leap-shell logged-out">
        <LoginBackdrop />
        <LoginStage station={view?.station_code} cafeName={cafeName}>
          <ClientLogin
            cafeName={cafeName}
            onSuccess={onSignedIn}
            error={error}
            locked
            holderName={view?.holder_name || name}
            holderUsername={view?.holder_username || ""}
            remaining={remaining}
          />
        </LoginStage>
      </main>
    )
  }

  if (!loggedIn) {
    return (
      <main className="client-shell leap-shell logged-out">
        <LoginBackdrop />
        <LoginStage station={view?.station_code} cafeName={cafeName}>
          <ClientLogin cafeName={cafeName} onSuccess={onSignedIn} error={error} />
        </LoginStage>
      </main>
    )
  }

  return (
    <main className="client-shell leap-shell logged-in" onClick={closeChrome}>
      <LeapBackdrop />
      <div className="leap-app">
        <header className="leap-top circuit-top">
          <AuthBrand compact cafeName={cafeName} />
          <nav className="leap-pills">
            {NAV.map((item) => (
              <button
                key={item.id}
                type="button"
                className={nav === item.id ? "active" : ""}
                onClick={(event) => {
                  event.stopPropagation()
                  setNav(item.id)
                  setQuery("")
                  closeChrome()
                }}
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className="circuit-tools">
            <button
              className="circuit-icon"
              type="button"
              aria-label="Help"
              onClick={(event) => {
                event.stopPropagation()
                setMenu(false)
                setPanel((open) => (open === "help" ? "" : "help"))
              }}
            >
              ?
            </button>
            <button
              className="circuit-icon"
              type="button"
              aria-label={muted ? "Unmute" : "Mute"}
              onClick={(event) => {
                event.stopPropagation()
                setMuted((quiet) => !quiet)
              }}
            >
              <VolumeIcon muted={muted} />
            </button>
            <button
              className={`circuit-icon${alerts.length ? " alert" : ""}`}
              type="button"
              aria-label="Alerts"
              onClick={(event) => {
                event.stopPropagation()
                setMenu(false)
                setPanel((open) => (open === "alerts" ? "" : "alerts"))
              }}
            >
              <BellIcon />
              {alerts.length ? <i /> : null}
            </button>
            <button
              className="circuit-icon"
              type="button"
              aria-label="Lock PC"
              onClick={(event) => {
                event.stopPropagation()
                setMenu(false)
                lockPc()
              }}
            >
              <LockIcon />
            </button>
            <div className="circuit-account">
              <button
                className="circuit-chip"
                type="button"
                aria-label="Account"
                aria-expanded={menu}
                onClick={(event) => {
                  event.stopPropagation()
                  setPanel("")
                  setMenu((open) => !open)
                }}
              >
                <span className="leap-avatar">{(name || "P").slice(0, 1).toUpperCase()}</span>
                <span>
                  <strong>{name}</strong>
                  <small>{formatRemain(remaining)}</small>
                </span>
                <b aria-hidden="true">▾</b>
              </button>
              {menu ? (
                <AccountMenu
                  name={name}
                  station={station}
                  remaining={remaining}
                  wallet={wallet}
                  onAccount={() => {
                    setMenu(false)
                    setPanel("account")
                  }}
                  onSettings={() => {
                    setMenu(false)
                    setPanel("settings")
                  }}
                  onLock={lockPc}
                  onSignOut={signOut}
                />
              ) : null}
            </div>
            <button
              className={`circuit-pause${view?.paused ? " paused" : ""}`}
              type="button"
              aria-label={view?.paused ? "Paused" : "Pause"}
              onClick={(event) => {
                event.stopPropagation()
                setMenu(false)
                setPanel("alerts")
              }}
            >
              <PauseIcon paused={Boolean(view?.paused)} />
            </button>
          </div>
        </header>
        {warning ? <p className="leap-warn">{warning}</p> : null}
        {view?.paused ? <p className="leap-warn">Paused. The desk stopped this session clock.</p> : null}
        {view?.screen_locked ? <p className="leap-warn">Floor lock. Ask the desk to unlock this PC.</p> : null}
        {view?.player_message ? <p className="leap-note">{view.player_message}</p> : null}
        {needsRecharge ? (
          <section className="leap-recharge">
            <p className="leap-kicker">Account</p>
            <h1>Recharge</h1>
            <p>{name}, this GD account has no PC time.</p>
            <p>Pay at the desk. This screen unlocks when time is added.</p>
            <button className="leap-choice" type="button" onClick={() => setPanel("account")}>
              Open Account
            </button>
            {hudLines(view).map((line) => (
              <p key={line}>{line}</p>
            ))}
          </section>
        ) : null}
        {canPlay && nav === "home" ? (
          <HomeBoard
            cafeName={cafeName}
            station={station}
            name={name}
            remaining={remaining}
            view={view}
            games={games}
            apps={apps}
            recent={recent}
            onLaunch={launch}
            muted={muted}
            onAllGames={() => {
              setNav("games")
              setQuery("")
            }}
            save={
              view?.launched_app ? (
                <CloudSave
                  token={token}
                  game={catalog.find((item) => item.id === view.launched_app)}
                  onChanged={reload}
                />
              ) : null
            }
          />
        ) : null}
        {canPlay && nav !== "home" ? (
          <Library
            nav={nav}
            query={query}
            onQuery={setQuery}
            tiles={tilesFor(nav, catalog, query)}
            launchers={apps}
            recent={recent}
            onLaunch={launch}
            save={
              view?.launched_app ? (
                <CloudSave
                  token={token}
                  game={catalog.find((item) => item.id === view.launched_app)}
                  onChanged={reload}
                />
              ) : null
            }
          />
        ) : null}
        {view?.launched_app ? <p className="leap-starting">Starting {view.launched_app}</p> : null}
        {error ? <p className="error leap-error">{error}</p> : null}
        {canPlay && welcome ? (
          <WelcomeCard cafeName={cafeName} station={station} name={name} onEnter={dismissWelcome} />
        ) : null}
        {panel === "account" ? (
          <div className="gd-account-overlay" onClick={(event) => event.stopPropagation()}>
            <AccountBoard
              token={token}
              cafeName={cafeName}
              remaining={remaining}
              onClose={closeChrome}
              onProfile={(profile) => {
                if (profile.display_name) {
                  sessionStorage.setItem(NAME_KEY, profile.display_name)
                  setName(profile.display_name)
                }
              }}
            />
          </div>
        ) : null}
        {panel && panel !== "account" ? (
          <ChromePanel
            panel={panel}
            cafeName={cafeName}
            name={name}
            station={station}
            remaining={remaining}
            wallet={wallet}
            muted={muted}
            alerts={alerts}
            membership={view?.membership_name}
            onMute={() => setMuted((quiet) => !quiet)}
            onLock={lockPc}
            onClose={closeChrome}
          />
        ) : null}
        <div className="leap-edge" />
      </div>
    </main>
  )
}

const NAV = [
  { id: "home", label: "Home" },
  { id: "games", label: "Games" },
  { id: "apps", label: "Apps" },
]

function LoginStage({ station, children, cafeName }) {
  const [clock, setClock] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setClock(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return (
    <div className="leap-login-stage">
      <header className="leap-login-top">
        <AuthBrand cafeName={cafeName} />
      </header>
      {children}
      <footer className="leap-login-foot">
        <span>{station || "PC"}</span>
        <span>
          {clock.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false })}
        </span>
      </footer>
    </div>
  )
}

function HomeBoard({ cafeName, station, name, remaining, view, games, apps, recent = [], onLaunch, onAllGames, save = null, muted = true }) {
  const featured = continueTile(games, recent)
  const titles = games.filter(isTitle)
  const recents = recent.filter(isTitle)
  const strip = [...recents, ...titles.filter((item) => !recents.some((recentItem) => recentItem.id === item.id))].slice(0, 8)
  const [pickedId, setPickedId] = useState("")
  const showcase = strip.find((item) => item.id === pickedId) || featured || strip[0] || null
  const art = coverArt(showcase || { id: "gd", name: "Home" })
  return (
    <section
      className="leap-home"
      style={{
        "--hero": art.from,
        "--hero-to": art.to,
        "--hero-ink": art.ink,
        "--hero-image": art.hero ? `url(${art.hero})` : "none",
      }}
    >
      <div className="leap-home-main">
        <FeatureVideo item={showcase} poster={art.hero || art.image} muted={muted} />
        <div className="leap-coverstrip">
          {strip.map((item) => (
            <Poster
              key={item.id}
              item={item}
              selected={showcase?.id === item.id}
              compact
              onLaunch={() => setPickedId(item.id)}
            />
          ))}
        </div>
        {showcase ? (
          <div className="leap-feature">
            <div className="leap-feature-copy">
              <p>{recents.some((item) => item.id === showcase.id) ? "Continue" : "Featured"}</p>
              <h1>{showcase.name}</h1>
              <small>
                {launcherKey(showcase)} · {tileNote(showcase)}
              </small>
              <button className="leap-go" type="button" onClick={() => onLaunch(showcase)} disabled={showcase.installed === false}>
                Play now
              </button>
            </div>
            {art.logo ? (
              <img className="leap-feature-logo" src={art.logo} alt="" />
            ) : (
              <div className="leap-feature-art" aria-hidden="true">
                {art.mark}
              </div>
            )}
          </div>
        ) : (
          <div className="leap-feature">
            <div className="leap-feature-copy">
              <h1>Home</h1>
            </div>
          </div>
        )}
      </div>
      <aside className="leap-side">
        <div className="leap-welcome">
          <p>Welcome to</p>
          <strong>{cafeName}</strong>
          <small>
            {name} · {station}
          </small>
        </div>
        <div className="leap-time-card">
          <p>Time to logout</p>
          <strong>{formatClock(remaining)}</strong>
          {hudLines(view).map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>
        <div className="leap-launchers">
          <h2>Apps</h2>
          <div>
            {apps.map((item) =>
              coverArt(item).image ? (
                <Poster key={item.id} item={item} onLaunch={onLaunch} />
              ) : (
                <AppTile key={item.id} item={item} onLaunch={onLaunch} compact />
              ),
            )}
          </div>
        </div>
        <button type="button" className="leap-all wide" onClick={onAllGames}>
          All games
        </button>
        {save}
      </aside>
    </section>
  )
}

function Library({ nav, query, onQuery, tiles, launchers, recent, onLaunch, save = null }) {
  const keys = filterKeys(tiles)
  const [filter, setFilter] = useState("")
  useEffect(() => {
    setFilter("")
  }, [nav])
  const shown = filter ? tiles.filter((item) => launcherKey(item) === filter || item.genre === filter) : tiles
  const steamTile = launchers.find((item) => item.id === "steam")
  const needle = query.trim().toLowerCase()
  const steamShown =
    nav === "games" &&
    steamTile &&
    (!filter || launcherKey(steamTile) === filter || steamTile.genre === filter) &&
    (!needle || `${steamTile.name} ${steamTile.blurb || ""}`.toLowerCase().includes(needle))
  const titles = shown.filter((item) => (nav === "apps" ? true : isTitle(item) || item.id === "games"))
  const posters = nav === "games" ? [...(steamShown ? [steamTile] : []), ...titles] : titles
  const recentShown = recent
    .filter((item) => (nav === "apps" ? item.group === "apps" : isTitle(item)))
    .filter((item) => !filter || launcherKey(item) === filter || item.genre === filter)
  return (
    <section className="leap-library">
      <aside className="leap-tags">
        <h1>{nav === "apps" ? "Apps" : "Games"}</h1>
        <p>Browse by tag</p>
        <button type="button" className={!filter ? "active" : ""} onClick={() => setFilter("")}>
          All
        </button>
        {keys.map((item) => (
          <button key={item} type="button" className={filter === item ? "active" : ""} onClick={() => setFilter(item)}>
            {item}
          </button>
        ))}
      </aside>
      <div className="leap-library-main">
        <header className="leap-library-head">
          <h1>{nav === "apps" ? `${shown.length} apps available` : `Discover ${titles.filter(isTitle).length} games available`}</h1>
          <label className="leap-search">
            <span>Search</span>
            <input
              value={query}
              onChange={(event) => onQuery(event.target.value)}
              placeholder={nav === "apps" ? "Search app" : "Search game"}
            />
          </label>
        </header>
        {nav === "games" && !query ? (
          <section className="leap-shelf">
            <header>
              <h2>Access your own games</h2>
            </header>
            <div className="leap-appgrid wide">
              {launchers.map((item) =>
                coverArt(item).image ? (
                  <Poster key={item.id} item={item} onLaunch={onLaunch} />
                ) : (
                  <AppTile key={item.id} item={item} onLaunch={onLaunch} />
                ),
              )}
            </div>
          </section>
        ) : null}
        {recentShown.length && !query ? (
          <Shelf title={nav === "apps" ? "Recently used" : "Recently played"} items={recentShown.slice(0, 8)} onLaunch={onLaunch} compact={nav === "apps"} />
        ) : null}
        <section className="leap-shelf">
          <header>
            <h2>{nav === "apps" ? "All apps" : "All games"}</h2>
          </header>
          {posters.length ? (
            nav === "apps" && posters.some((item) => !coverArt(item).image) ? (
              <div className="leap-appgrid wide">
                {posters.map((item) =>
                  coverArt(item).image ? (
                    <Poster key={item.id} item={item} onLaunch={onLaunch} />
                  ) : (
                    <AppTile key={item.id} item={item} onLaunch={onLaunch} />
                  ),
                )}
              </div>
            ) : (
              <div className="leap-grid">
                {posters.map((item) => (
                  <Poster key={item.id} item={item} onLaunch={onLaunch} />
                ))}
              </div>
            )
          ) : (
            <p className="leap-empty">Nothing matches that search.</p>
          )}
        </section>
        {save}
      </div>
    </section>
  )
}

function Shelf({ title, items, onLaunch, actionLabel, onAction, compact = false }) {
  if (!items.length) {
    return null
  }
  return (
    <section className="leap-shelf">
      <header>
        <h2>{title}</h2>
        {actionLabel ? (
          <button type="button" className="leap-all" onClick={onAction}>
            {actionLabel}
          </button>
        ) : null}
      </header>
      <div className={compact ? "leap-appgrid wide" : "leap-row"}>
        {items.map((item) =>
          coverArt(item).image ? (
            <Poster key={item.id} item={item} onLaunch={onLaunch} compact={!compact && item.group !== "apps"} />
          ) : compact || item.group === "apps" ? (
            <AppTile key={item.id} item={item} onLaunch={onLaunch} />
          ) : (
            <Poster key={item.id} item={item} onLaunch={onLaunch} compact />
          ),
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

function posterCaption(item) {
  const name = String(item?.name || "").trim()
  const caption = String(item?.genre || launcherKey(item) || tileNote(item) || "").trim()
  if (!caption || caption.toLowerCase() === name.toLowerCase()) {
    return ""
  }
  return caption
}

function useGameVideo(id) {
  const [src, setSrc] = useState("")

  useEffect(() => {
    const videoId = String(id || "").trim()
    if (!videoId) {
      setSrc("")
      return undefined
    }
    let cancelled = false
    const path = `/videos/${videoId}.mp4`
    fetch(path, { method: "HEAD" })
      .then((response) => {
        const type = response.headers.get("content-type") || ""
        if (!cancelled) {
          setSrc(response.ok && type.includes("video") ? path : "")
        }
      })
      .catch(() => {
        if (!cancelled) {
          setSrc("")
        }
      })
    return () => {
      cancelled = true
    }
  }, [id])

  return src
}

function TileVideo({ src, className = "", poster = "", muted = true }) {
  if (!src) {
    return null
  }
  return (
    <video
      className={className}
      src={src}
      poster={poster || undefined}
      muted={muted}
      loop
      autoPlay
      playsInline
      preload="metadata"
      aria-hidden="true"
    />
  )
}

function FeatureVideo({ item, poster = "", muted = true }) {
  const gameSrc = useGameVideo(item?.id)
  const src = gameSrc || (item?.id ? TEMP_TILE_VIDEO : "")
  return <TileVideo key={src + (item?.id || "")} className="leap-feature-video" src={src} poster={poster} muted={muted} />
}

function Poster({ item, onLaunch, compact = false, selected = false }) {
  const art = coverArt(item)
  const caption = posterCaption(item)
  return (
    <button
      type="button"
      className={`leap-poster${compact ? " compact" : ""}${selected ? " selected" : ""}`}
      style={{ "--cover": art.from, "--cover-to": art.to, "--cover-ink": art.ink }}
      aria-label={item.name}
      onClick={() => onLaunch(item)}
      disabled={item.installed === false}
    >
      <span aria-hidden="true">
        {art.image ? <img src={art.image} alt="" /> : <b>{art.mark}</b>}
        <em>Play</em>
      </span>
      {compact ? null : <strong>{item.name}</strong>}
      {compact || !caption ? null : <small>{caption}</small>}
    </button>
  )
}

function AppTile({ item, onLaunch, compact = false }) {
  return (
    <button
      type="button"
      className={`leap-apptile launcher ${item.id}${compact ? " compact" : ""}`}
      onClick={() => onLaunch(item)}
      disabled={item.installed === false}
    >
      <LauncherIcon id={item.id} />
      <strong>{item.name}</strong>
      {compact ? null : <small>{item.blurb || tileNote(item)}</small>}
    </button>
  )
}

function LoginBackdrop() {
  const videoRef = useRef(null)

  useEffect(() => {
    const video = videoRef.current
    if (!video) {
      return undefined
    }
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    if (reduce) {
      video.pause()
      return undefined
    }
    const play = () => {
      video.play().catch(() => {})
    }
    play()
    video.addEventListener("canplay", play)
    return () => video.removeEventListener("canplay", play)
  }, [])

  return (
    <video
      className="leap-backdrop leap-login-video"
      ref={videoRef}
      src="/login-bg.mp4"
      autoPlay
      muted
      loop
      playsInline
      preload="auto"
      aria-hidden="true"
    />
  )
}

function LeapBackdrop() {
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) {
      return undefined
    }
    const context = canvas.getContext("2d")
    if (!context) {
      return undefined
    }
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    const blobs = [
      { x: 0.18, y: 0.22, r: 0.42, color: "40, 78, 120", speed: 0.00022 },
      { x: 0.82, y: 0.68, r: 0.38, color: "28, 92, 108", speed: 0.0002 },
      { x: 0.5, y: 0.1, r: 0.28, color: "70, 62, 140", speed: 0.00026 },
      { x: 0.28, y: 0.84, r: 0.26, color: "24, 48, 78", speed: 0.00018 },
    ]
    let frame = 0

    function resize() {
      const scale = Math.min(window.devicePixelRatio || 1, 1.5)
      canvas.width = Math.max(1, Math.floor(canvas.clientWidth * scale))
      canvas.height = Math.max(1, Math.floor(canvas.clientHeight * scale))
      context.setTransform(scale, 0, 0, scale, 0, 0)
    }

    function draw(time) {
      const width = canvas.clientWidth
      const height = canvas.clientHeight
      context.fillStyle = "#141416"
      context.fillRect(0, 0, width, height)
      for (const blob of blobs) {
        const x = (blob.x + Math.sin(time * blob.speed + blob.y * 7) * 0.08) * width
        const y = (blob.y + Math.cos(time * blob.speed * 1.25 + blob.x * 5) * 0.07) * height
        const glow = context.createRadialGradient(x, y, 0, x, y, blob.r * Math.max(width, height))
        glow.addColorStop(0, `rgba(${blob.color}, 0.42)`)
        glow.addColorStop(1, `rgba(${blob.color}, 0)`)
        context.fillStyle = glow
        context.fillRect(0, 0, width, height)
      }
      if (!reduce) {
        frame = window.requestAnimationFrame(draw)
      }
    }

    resize()
    draw(0)
    window.addEventListener("resize", resize)
    return () => {
      window.cancelAnimationFrame(frame)
      window.removeEventListener("resize", resize)
    }
  }, [])

  return <canvas className="leap-backdrop" ref={canvasRef} aria-hidden="true" />
}

function LauncherIcon({ id }) {
  const paths = {
    steam: "M11.979 0C5.678 0 .511 4.86.022 11.037l6.432 2.658c.545-.371 1.203-.59 1.912-.59.063 0 .125.004.188.006l2.861-4.142V8.91c0-2.495 2.028-4.524 4.524-4.524 2.494 0 4.524 2.031 4.524 4.527s-2.03 4.525-4.524 4.525h-.105l-4.076 2.911c0 .052.004.105.004.159 0 1.875-1.515 3.396-3.39 3.396-1.635 0-3.016-1.173-3.331-2.727L.436 15.27C1.862 20.307 6.486 24 11.979 24c6.627 0 11.999-5.373 11.999-12S18.605 0 11.979 0zM7.54 18.21l-1.473-.61c.262.543.714.999 1.314 1.25 1.297.539 2.793-.076 3.332-1.375.263-.63.264-1.319.005-1.949s-.75-1.121-1.377-1.383c-.624-.26-1.29-.249-1.878-.03l1.523.63c.956.4 1.409 1.5 1.009 2.455-.397.957-1.497 1.41-2.454 1.012H7.54zm11.415-9.303c0-1.662-1.353-3.015-3.015-3.015-1.665 0-3.015 1.353-3.015 3.015 0 1.665 1.35 3.015 3.015 3.015 1.663 0 3.015-1.35 3.015-3.015zm-5.273-.005c0-1.252 1.013-2.266 2.265-2.266 1.249 0 2.266 1.014 2.266 2.266 0 1.251-1.017 2.265-2.266 2.265-1.253 0-2.265-1.014-2.265-2.265z",
    riot: "M13.458.86 0 7.093l3.353 12.761 2.552-.313-.701-8.024.838-.373 1.447 8.202 4.361-.535-.775-8.857.83-.37 1.591 9.025 4.412-.542-.849-9.708.84-.374 1.74 9.87L24 17.318V3.5Zm.316 19.356.222 1.256L24 23.14v-4.18l-10.22 1.256Z",
    discord: "M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z",
    epic: "M3.537 0C2.165 0 1.66.506 1.66 1.879V18.44a4.262 4.262 0 00.02.433c.031.3.037.59.316.92.027.033.311.245.311.245.153.075.258.13.43.2l8.335 3.491c.433.199.614.276.928.27h.002c.314.006.495-.071.928-.27l8.335-3.492c.172-.07.277-.124.43-.2 0 0 .284-.211.311-.243.28-.33.285-.621.316-.92a4.261 4.261 0 00.02-.434V1.879c0-1.373-.506-1.88-1.878-1.88zm13.366 3.11h.68c1.138 0 1.688.553 1.688 1.696v1.88h-1.374v-1.8c0-.369-.17-.54-.523-.54h-.235c-.367 0-.537.17-.537.539v5.81c0 .369.17.54.537.54h.262c.353 0 .523-.171.523-.54V8.619h1.373v2.143c0 1.144-.562 1.71-1.7 1.71h-.694c-1.138 0-1.7-.566-1.7-1.71V4.82c0-1.144.562-1.709 1.7-1.709zm-12.186.08h3.114v1.274H6.117v2.603h1.648v1.275H6.117v2.774h1.74v1.275h-3.14zm3.816 0h2.198c1.138 0 1.7.564 1.7 1.708v2.445c0 1.144-.562 1.71-1.7 1.71h-.799v3.338h-1.4zm4.53 0h1.4v9.201h-1.4zm-3.13 1.235v3.392h.575c.354 0 .523-.171.523-.54V4.965c0-.368-.17-.54-.523-.54zm-3.74 10.147a1.708 1.708 0 01.591.108 1.745 1.745 0 01.49.299l-.452.546a1.247 1.247 0 00-.308-.195.91.91 0 00-.363-.068.658.658 0 00-.28.06.703.703 0 00-.224.163.783.783 0 00-.151.243.799.799 0 00-.056.299v.008a.852.852 0 00.056.31.7.7 0 00.157.245.736.736 0 00.238.16.774.774 0 00.303.058.79.79 0 00.445-.116v-.339h-.548v-.565H7.37v1.255a2.019 2.019 0 01-.524.307 1.789 1.789 0 01-.683.123 1.642 1.642 0 01-.602-.107 1.46 1.46 0 01-.478-.3 1.371 1.371 0 01-.318-.455 1.438 1.438 0 01-.115-.58v-.008a1.426 1.426 0 01.113-.57 1.449 1.449 0 01.312-.46 1.418 1.418 0 01.474-.309 1.58 1.58 0 01.598-.111 1.708 1.708 0 01.045 0zm11.963.008a2.006 2.006 0 01.612.094 1.61 1.61 0 01.507.277l-.386.546a1.562 1.562 0 00-.39-.205 1.178 1.178 0 00-.388-.07.347.347 0 00-.208.052.154.154 0 00-.07.127v.008a.158.158 0 00.022.084.198.198 0 00.076.066.831.831 0 00.147.06c.062.02.14.04.236.061a3.389 3.389 0 01.43.122 1.292 1.292 0 01.328.17.678.678 0 01.207.24.739.739 0 01.071.337v.008a.865.865 0 01-.081.382.82.82 0 01-.229.285 1.032 1.032 0 01-.353.18 1.606 1.606 0 01-.46.061 2.16 2.16 0 01-.71-.116 1.718 1.718 0 01-.593-.346l.43-.514c.277.223.578.335.9.335a.457.457 0 00.236-.05.157.157 0 00.082-.142v-.008a.15.15 0 00-.02-.077.204.204 0 00-.073-.066.753.753 0 00-.143-.062 2.45 2.45 0 00-.233-.062 5.036 5.036 0 01-.413-.113 1.26 1.26 0 01-.331-.16.72.72 0 01-.222-.243.73.73 0 01-.082-.36v-.008a.863.863 0 01.074-.359.794.794 0 01.214-.283 1.007 1.007 0 01.34-.185 1.423 1.423 0 01.448-.066 2.006 2.006 0 01.025 0zm-9.358.025h.742l1.183 2.81h-.825l-.203-.499H8.623l-.198.498h-.81zm2.197.02h.814l.663 1.08.663-1.08h.814v2.79h-.766v-1.602l-.711 1.091h-.016l-.707-1.083v1.593h-.754zm3.469 0h2.235v.658h-1.473v.422h1.334v.61h-1.334v.442h1.493v.658h-2.255zm-5.3.897l-.315.793h.624zm-1.145 5.19h8.014l-4.09 1.348z",
  }
  return (
    <svg className="leap-launcher-icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={paths[id] || paths.steam} fill="currentColor" />
    </svg>
  )
}

function AccountMenu({ name, station, remaining, wallet, onAccount, onSettings, onLock, onSignOut }) {
  return (
    <div className="circuit-menu" onClick={(event) => event.stopPropagation()}>
      <p className="circuit-menu-kicker">Account balance</p>
      <div className="circuit-menu-balance">
        <span>₹{wallet || "0.00"}</span>
        <span>{formatRemain(remaining)}</span>
      </div>
      <p className="circuit-menu-name">{name}</p>
      <button type="button" onClick={onAccount}>
        Account
      </button>
      <button type="button" onClick={onSettings}>
        PC Settings
      </button>
      <button type="button" className="circuit-lock" onClick={onLock}>
        Lock PC
      </button>
      <button type="button" className="circuit-logout" onClick={onSignOut}>
        Log out
      </button>
      <footer>
        <strong>{station}</strong>
        <small>{CLIENT_VERSION}</small>
      </footer>
    </div>
  )
}

function WelcomeCard({ cafeName, station, name, onEnter }) {
  return (
    <div className="circuit-welcome" onClick={onEnter}>
      <section className="circuit-welcome-card" onClick={(event) => event.stopPropagation()}>
        <p>Welcome to</p>
        <AuthBrand cafeName={cafeName} />
        <small>
          {name} · {station}
        </small>
        <button className="leap-go" type="button" onClick={onEnter}>
          Continue
        </button>
      </section>
    </div>
  )
}

function ChromePanel({ panel, cafeName, name, station, remaining, wallet, muted, alerts, membership, onMute, onLock, onClose }) {
  const title = panel === "help" ? "Help" : panel === "alerts" ? "Alerts" : panel === "settings" ? "PC Settings" : "Account"
  return (
    <div className="circuit-panel-wrap" onClick={onClose}>
      <section className="circuit-panel" onClick={(event) => event.stopPropagation()}>
        <header>
          <h2>{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>
        {panel === "help" ? (
          <>
            <p>Ask the desk to recharge this GD account. Home unlocks when PC time is added.</p>
            <p>Use Home, Games, and Apps to launch Steam, Discord, Riot, Epic, and the games on this PC.</p>
            <p>Lock PC from the lock icon, the account menu, or PC Settings when you step away. Enter your password to play again. Time keeps running.</p>
            <p>Log out from the account menu when you finish. Unused time stays on the account.</p>
          </>
        ) : null}
        {panel === "alerts" ? (
          alerts.length ? (
            alerts.map((line) => <p key={line}>{line}</p>)
          ) : (
            <p>No new alerts. Pause and floor lock stay with the desk.</p>
          )
        ) : null}
        {panel === "account" ? (
          <>
            <p>
              <strong>{name}</strong>
            </p>
            <p>{station}</p>
            <p>Wallet ₹{wallet || "0.00"}</p>
            <p>Time left {formatRemain(remaining)}</p>
            {membership ? <p>Membership {membership}</p> : null}
            <p>{cafeName}</p>
          </>
        ) : null}
        {panel === "settings" ? (
          <>
            <p>This PC is {station}.</p>
            <button className="leap-go" type="button" onClick={onMute}>
              {muted ? "Unmute Home video" : "Mute Home video"}
            </button>
            <button className="leap-choice circuit-lock" type="button" onClick={onLock}>
              Lock PC
            </button>
            <p>Lock keeps you signed in. Enter your password to play again. Time keeps running.</p>
          </>
        ) : null}
      </section>
    </div>
  )
}

function VolumeIcon({ muted }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor" />
      {muted ? <path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" strokeWidth="1.8" fill="none" /> : <path d="M16 8.5c1.4 1 1.4 6 0 7" stroke="currentColor" strokeWidth="1.8" fill="none" />}
    </svg>
  )
}

function BellIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 4a5 5 0 0 1 5 5v3.2l1.4 2.3H5.6L7 12.2V9a5 5 0 0 1 5-5z" fill="currentColor" />
      <path d="M10 18a2 2 0 0 0 4 0" stroke="currentColor" strokeWidth="1.6" fill="none" />
    </svg>
  )
}

function LockIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" strokeWidth="1.8" />
      <rect x="6" y="11" width="12" height="9" rx="2" fill="currentColor" />
    </svg>
  )
}

function PauseIcon({ paused }) {
  if (paused) {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M8 6l10 6-10 6V6z" fill="currentColor" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M8 6h3v12H8zm5 0h3v12h-3z" fill="currentColor" />
    </svg>
  )
}

function AuthBrand({ compact = false, cafeName = "Gamers District" }) {
  const mark = (cafeName || "GD").split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase()
  return (
    <div className={compact ? "leap-brand compact" : "leap-brand"}>
      <span>{mark || "GD"}</span>
      <strong>{cafeName || "GD OS"}</strong>
    </div>
  )
}

function ClientLogin({ cafeName, onSuccess, error, locked = false, holderName = "", holderUsername = "", remaining = 0 }) {
  const options = useAuthOptions()
  const [mode, setMode] = useState("signin")
  const [displayName, setDisplayName] = useState("")
  const [mobile, setMobile] = useState("")
  const [email, setEmail] = useState("")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [localError, setLocalError] = useState("")
  const [notice, setNotice] = useState("")
  const [googleToken, setGoogleToken] = useState("")
  const creating = mode === "create"
  const registering = mode === "register"
  const lockUser = holderUsername || holderName
  const ready = registering
    ? Boolean(displayName.trim() && mobile.trim() && email.trim() && username.trim() && password)
    : locked
      ? Boolean(lockUser && password)
      : Boolean(username.trim() && password)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setLocalError("")
    setNotice("")
    try {
      const path = registering ? "/customers/register" : "/customers/login"
      const payload = registering
        ? { username, password, display_name: displayName, mobile, email }
        : { username: locked ? lockUser : username, password }
      const body = await api(path, { method: "POST", body: payload })
      if (body.needs_verification) {
        setNotice(`Check ${body.email} for a verification link, then sign in.`)
        setMode("signin")
        return
      }
      onSuccess(body.access_token, body.customer.display_name)
    } catch (err) {
      setLocalError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function onGoogle(idToken, nextMobile) {
    setBusy(true)
    setLocalError("")
    try {
      const body = await finishGoogle(idToken, nextMobile)
      if (body.needs_mobile) {
        setGoogleToken(idToken)
        setMode("google-mobile")
        return
      }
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

  if (creating && !locked) {
    return (
      <section className="leap-auth">
        <AuthBrand cafeName={cafeName} />
        <h1>Create account</h1>
        <p>Create a GD account on this PC.</p>
        <button className="leap-choice" type="button" onClick={() => switchMode("register")}>
          Register with email
        </button>
        <GoogleSignIn clientId={options.google_client_id} onCredential={onGoogle} onError={setLocalError} caption="Continue with" />
        {localError ? <p className="error">{localError}</p> : null}
        <p className="leap-switch">
          Already have an account?{" "}
          <button type="button" onClick={() => switchMode("signin")}>
            Log in
          </button>
        </p>
      </section>
    )
  }

  if (mode === "google-mobile") {
    return (
      <form
        className="leap-auth"
        onSubmit={(event) => {
          event.preventDefault()
          onGoogle(googleToken, mobile)
        }}
      >
        <AuthBrand cafeName={cafeName} />
        <h1>Finish Google sign-in</h1>
        <p>Enter the mobile number for this GD account.</p>
        <label>
          Mobile
          <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" placeholder="Mobile" />
        </label>
        {localError ? <p className="error">{localError}</p> : null}
        <button className="leap-go" type="submit" disabled={busy || !mobile.trim()}>
          Continue
        </button>
      </form>
    )
  }

  return (
    <form className="leap-auth" onSubmit={submit}>
      <AuthBrand cafeName={cafeName} />
      <h1>{locked ? "PC locked" : registering ? "Register with email" : "Log in"}</h1>
      {locked ? <p className="leap-lock-user">{lockUser || "This account"}</p> : null}
      <p>
        {locked
          ? `Enter the password to continue. ${formatRemain(remaining)} left.`
          : registering
            ? "Enter your details to create this GD account."
            : "Log in with your GD account"}
      </p>
      {registering ? (
        <>
          <label>
            Name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" placeholder="Name" />
          </label>
          <label>
            Email
            <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="Email" />
          </label>
          <label>
            Mobile
            <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" placeholder="Mobile" />
          </label>
        </>
      ) : null}
      {locked ? null : (
        <label>
          Email or Username
          <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" placeholder="Email or Username" />
        </label>
      )}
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
      {notice ? <p className="takings">{notice}</p> : null}
      <button className="leap-go" type="submit" disabled={busy || !ready}>
        {locked ? "Unlock" : registering ? "Create account" : "Log in"}
      </button>
      {!registering ? <GoogleSignIn clientId={options.google_client_id} onCredential={onGoogle} onError={setLocalError} caption="Continue with" /> : null}
      {locked ? null : registering ? (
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
    </form>
  )
}

export { formatClock, formatRemain, tilesFor, WARNINGS }
