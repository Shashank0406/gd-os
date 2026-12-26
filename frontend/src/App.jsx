import { useEffect, useMemo, useRef, useState } from "react"

import { api } from "./api.js"
import {
  endButtonLabel,
  floorOccupancy,
  formatPlayClock,
  isOvertime,
  overtimeCue,
  playedSeconds,
  playClockLine,
  playOvertimeChime,
  runningCharge,
  runningDue,
  tileLabel,
  tileMatches,
  tileShown,
  tileStripe,
  uniqueMatch,
} from "./floorTile.js"
import { memberHourly, prepaidDue } from "./money.js"
import { Office } from "./Office.jsx"

const TOKEN_KEY = "gd-os-staff-token"
const NAME_KEY = "gd-os-staff-name"
const GROUPS = [
  ["PC", "PCs"],
  ["PS5", "PS5"],
  ["RACING_SIMULATOR", "Racing sims"],
  ["ADMIN_WORKSTATION", "Cashier"],
]
const DURATIONS = [
  [1800, "30 min"],
  [3600, "1 hour"],
  [7200, "2 hours"],
  [10800, "3 hours"],
]
const METHODS = [
  ["CASH", "Cash"],
  ["UPI", "UPI"],
  ["CARD", "Card"],
]

function offerPrice(item) {
  if (!item) {
    return ""
  }
  return item.current_price_rupees || item.price_rupees
}

function offerLabel(item, symbol = "₹") {
  const price = offerPrice(item)
  const happy = item.happy_hour_open ? " · happy hour" : ""
  return `${item.name} · ${symbol}${price}${happy}`
}

function methodChoices(venue) {
  const allowed = venue?.payment_methods?.length ? venue.payment_methods : METHODS.map(([value]) => value)
  return METHODS.filter(([value]) => allowed.includes(value))
}

const FLOOR_FILTERS = [
  ["all", "All"],
  ["busy", "In session"],
  ["free", "Free"],
  ["attention", "Attention"],
]

export function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "")
  const [staffName, setStaffName] = useState(() => sessionStorage.getItem(NAME_KEY) || "")

  function signIn(nextToken, username) {
    sessionStorage.setItem(TOKEN_KEY, nextToken)
    sessionStorage.setItem(NAME_KEY, username)
    setToken(nextToken)
    setStaffName(username)
  }

  function signOut() {
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(NAME_KEY)
    setToken("")
    setStaffName("")
  }

  if (!token) {
    return <Login onSuccess={signIn} />
  }
  return <Desk token={token} staffName={staffName} onSignOut={signOut} onUnauthorized={signOut} />
}

function Login({ onSuccess }) {
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [cafeName, setCafeName] = useState("GD OS")

  useEffect(() => {
    api("/venue")
      .then((venue) => setCafeName(venue.cafe_name || "GD OS"))
      .catch(() => {})
  }, [])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      const body = await api("/auth/login", { method: "POST", body: { username, password } })
      onSuccess(body.access_token, body.username)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <form onSubmit={submit}>
        <p className="eyebrow">{cafeName}</p>
        <h1>Sign in</h1>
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

function Desk({ token, staffName, onSignOut, onUnauthorized }) {
  const [stations, setStations] = useState([])
  const [sessions, setSessions] = useState([])
  const [pricing, setPricing] = useState({ plans: [], packages: [] })
  const [selectedCode, setSelectedCode] = useState("")
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [receipt, setReceipt] = useState(null)
  const [takings, setTakings] = useState(null)
  const [utilisation, setUtilisation] = useState(null)
  const [timeProducts, setTimeProducts] = useState([])
  const [role, setRole] = useState("")
  const [venue, setVenue] = useState({ cafe_name: "Gamers District", currency_symbol: "₹" })
  const [holds, setHolds] = useState([])
  const [posItems, setPosItems] = useState([])
  const [screen, setScreen] = useState("floor")
  const [nowMs, setNowMs] = useState(() => Date.now())
  const [floorQuery, setFloorQuery] = useState("")
  const [floorFilter, setFloorFilter] = useState("all")
  const overtimeSeen = useRef(null)
  const knownSessions = useRef(null)

  async function reload() {
    try {
      const [nextStations, nextSessions, nextPricing, nextTakings, nextUse, nextTime, nextVenue, nextHolds, nextPos] = await Promise.all([
        api("/stations", { token }),
        api("/sessions/active", { token }),
        api("/pricing", { token }),
        api("/reports/takings", { token }),
        api("/reports/utilisation", { token }),
        api("/time-products", { token }),
        api("/venue"),
        api("/reservations", { token }),
        api("/pos/items", { token }),
      ])
      setStations(nextStations)
      setSessions(nextSessions)
      setPricing({ ...nextPricing, time_products: nextTime })
      setTakings(nextTakings)
      setUtilisation(nextUse)
      setTimeProducts(nextTime)
      setVenue(nextVenue)
      setHolds(nextHolds)
      setPosItems(nextPos.filter((item) => item.is_active))
      setError("")
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.status === 0 ? "The café server is unreachable." : err.message)
    }
  }

  useEffect(() => {
    const clock = setInterval(() => setNowMs(Date.now()), 1000)
    return () => clearInterval(clock)
  }, [])

  useEffect(() => {
    document.title = `${venue.cafe_name || "GD OS"} · ${screen === "office" ? "Office" : "Floor"}`
  }, [venue.cafe_name, screen])

  useEffect(() => {
    let stopped = false
    api("/auth/me", { token })
      .then((me) => {
        if (!stopped) {
          setRole(me.role)
        }
      })
      .catch((err) => {
        if (err.status === 401) {
          onUnauthorized()
        }
      })
    reload()
    const timer = setInterval(reload, 2000)
    return () => {
      stopped = true
      clearInterval(timer)
    }
  }, [token])

  useEffect(() => {
    if (screen !== "floor") {
      return
    }
    const codes = sessions.map((item) => item.station_code)
    if (knownSessions.current == null) {
      knownSessions.current = new Set(codes)
      if (!selectedCode && sessions.length === 1) {
        setSelectedCode(sessions[0].station_code)
      }
      return
    }
    const arrived = sessions.find((item) => !knownSessions.current.has(item.station_code))
    knownSessions.current = new Set(codes)
    if (arrived && (!selectedCode || selectedCode === arrived.station_code)) {
      setSelectedCode(arrived.station_code)
    }
  }, [sessions, screen, selectedCode])

  useEffect(() => {
    if (screen !== "floor") {
      return
    }
    const code = uniqueMatch(stations, sessions, floorQuery)
    if (!code) {
      return
    }
    setSelectedCode(code)
    setNotice("")
    setReceipt(null)
  }, [floorQuery, stations, sessions, screen])

  useEffect(() => {
    if (screen !== "floor") {
      return
    }
    const { alerts, seen } = overtimeCue(sessions, nowMs, overtimeSeen.current)
    overtimeSeen.current = seen
    if (alerts.length === 0) {
      return
    }
    playOvertimeChime()
    const codes = sessions.filter((play) => alerts.includes(play.id)).map((play) => play.station_code)
    setNotice(`${codes.join(", ")} overtime`)
  }, [sessions, nowMs, screen])

  const canManage = role === "SUPER_ADMIN" || role === "MANAGER"
  const canOffice = role === "SUPER_ADMIN" || role === "MANAGER"

  const selected = stations.find((station) => station.code === selectedCode) || null
  const active = sessions.find((session) => session.station_code === selectedCode) || null
  const occupancy = floorOccupancy(stations)

  return (
    <main className={`desk ${screen === "office" ? "office-desk" : ""}`}>
      <header className="desk-bar">
        <div className="desk-brand">
          <p className="eyebrow">{venue.cafe_name}</p>
          <h1>{screen === "office" ? "Office" : "Floor"}</h1>
        </div>
        <div className="choices desk-nav">
          {canOffice ? (
            <>
              <button type="button" className={screen === "floor" ? "selected" : "secondary"} onClick={() => setScreen("floor")}>
                Floor
              </button>
              <button type="button" className={screen === "office" ? "selected" : "secondary"} onClick={() => setScreen("office")}>
                Office
              </button>
            </>
          ) : null}
          <span className="staff-chip">{staffName}</span>
          <button className="secondary" type="button" onClick={onSignOut}>
            Sign out
          </button>
        </div>
      </header>
      {error ? <p className="error desk-error">{error}</p> : null}
      {screen === "office" && canOffice ? (
        <Office
          token={token}
          role={role}
          staffName={staffName}
          pricing={pricing}
          stations={stations}
          venue={venue}
          onReload={reload}
          onUnauthorized={onUnauthorized}
        />
      ) : (
      <>
      <section className="floor">
        <div className="floor-toolbar">
          <div className="stat-row">
            {takings ? <p className="stat">{takingsLine(takings)}</p> : null}
            {utilisation ? <p className="stat">Used today {formatUse(utilisation.occupied_seconds)}</p> : null}
            <p className="stat">
              In session {occupancy.busy} of {occupancy.total}
            </p>
          </div>
          <label className="floor-search">
            Find on floor
            <input
              value={floorQuery}
              onChange={(event) => setFloorQuery(event.target.value)}
              placeholder="Name or station"
            />
          </label>
          <div className="choices">
            {FLOOR_FILTERS.map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={floorFilter === value ? "selected" : "secondary"}
                onClick={() => setFloorFilter(value)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {GROUPS.map(([deviceType, label]) => {
          const rows = stations.filter(
            (station) => station.device_type === deviceType && tileShown(station, sessions, floorFilter, nowMs),
          )
          if (rows.length === 0) {
            return null
          }
          return (
            <div className="group" key={deviceType}>
              <h2>{label}</h2>
              <div className="tiles">
                {rows.map((station) => (
                  <button
                    key={station.code}
                    type="button"
                    className={`tile ${station.status} ${station.code === selectedCode ? "selected" : ""} ${tileStripe(
                      station,
                      sessions,
                      nowMs,
                    )} ${tileMatches(station, sessions, floorQuery) ? "" : "dim"}`}
                    disabled={!station.is_billable}
                    onClick={() => {
                      setSelectedCode(station.code)
                      setNotice("")
                      setReceipt(null)
                    }}
                  >
                    <strong>{station.code}</strong>
                    <small>
                      {tileLabel(station, sessions, nowMs)}
                      {holdLine(holds, station.code, nowMs)}
                    </small>
                  </button>
                ))}
              </div>
            </div>
          )
        })}
        {stations.filter((station) => tileShown(station, sessions, floorFilter, nowMs)).length === 0 ? (
          <p>No stations in this view.</p>
        ) : null}
      </section>
      <section className="panel session-panel">
        {!selected ? <p className="empty-pick">Select a station to start, recharge, or end play.</p> : null}
        {!selected ? (
          <SnackSale
            token={token}
            items={posItems}
            venue={venue}
            onSold={reload}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
          />
        ) : null}
        {selected ? (
          <div className="panel-head">
            <p className="eyebrow">{selected.device_type.replaceAll("_", " ")}</p>
            <h2>{selected.code}</h2>
          </div>
        ) : null}
        {selected && !selected.is_billable ? <p>{selected.code} is the cashier workstation. It is not billed.</p> : null}
        {selected && selected.is_billable && active ? (
          <SessionPanel
            token={token}
            session={active}
            stations={stations}
            sessions={sessions}
            timeProducts={timeProducts}
            venue={venue}
            onChanged={reload}
            onMoved={setSelectedCode}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
            onReceipt={setReceipt}
            utilisation={utilisation}
            nowMs={nowMs}
          />
        ) : null}
        {selected && selected.is_billable && active ? (
          <SnackSale
            token={token}
            items={posItems}
            venue={venue}
            session={active}
            onSold={reload}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
          />
        ) : null}
        {selected && selected.is_billable && !active && selected.status === "AVAILABLE" ? (
          <StartPanel
            token={token}
            station={selected}
            pricing={pricing}
            timeProducts={timeProducts}
            venue={venue}
            onStarted={reload}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
            utilisation={utilisation}
            hold={coveringHold(holds, selected.code, nowMs)}
          />
        ) : null}
        {selected && selected.is_billable && !active && selected.status === "AVAILABLE" ? (
          <HoldPanel
            token={token}
            station={selected}
            holds={holds.filter((item) => item.station_code === selected.code)}
            onChanged={reload}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
          />
        ) : null}
        {holds.length > 0 && !selected ? (
          <div className="group holds">
            <h2>Holds</h2>
            {holds.map((item) => (
              <p key={item.id} className="takings">
                {item.station_code} · {item.holder_name} · {item.starts_at_local.slice(11, 16)}–{item.ends_at_local.slice(11, 16)}
              </p>
            ))}
          </div>
        ) : null}
        {selected && selected.is_billable && !active && canManage ? (
          <StatusControls
            token={token}
            station={selected}
            onChanged={reload}
            onUnauthorized={onUnauthorized}
          />
        ) : null}
        {selected && selected.is_billable && !active && selected.status !== "AVAILABLE" ? (
          <p>
            {selected.code} is {selected.status.replaceAll("_", " ").toLowerCase()}.
            {selected.maintenance_reason ? ` ${selected.maintenance_reason}` : ""}
          </p>
        ) : null}
        {receipt ? <Receipt slip={receipt} /> : null}
        {notice ? <div className="receipt">{notice}</div> : null}
      </section>
      </>
      )}
    </main>
  )
}

function StartPanel({ token, station, pricing, timeProducts = [], venue, utilisation, hold, onStarted, onUnauthorized, onNotice }) {
  const [lookup, setLookup] = useState("")
  const [matches, setMatches] = useState([])
  const [customer, setCustomer] = useState(null)
  const [mode, setMode] = useState(station.device_type === "PC" ? "ACCOUNT_TIME" : "PACKAGE_NOW")
  const [productCode, setProductCode] = useState("")
  const [packageCode, setPackageCode] = useState("")
  const [duration, setDuration] = useState(3600)
  const [method, setMethod] = useState("CASH")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  const plan = useMemo(() => planFor(pricing.plans, station), [pricing.plans, station])
  const packages = pricing.packages.filter(
    (item) => item.device_type === station.device_type && item.is_active && item.code !== "SIM-30-HH",
  )
  const simHappy = (pricing.packages || []).find((item) => item.code === "SIM-30-HH" && item.is_active)
  const usesPackage = mode === "PACKAGE_NOW" || mode === "PACKAGE_LATER"
  const hourlyShown = plan ? shownRate(plan) : ""
  function packagePrice(item) {
    if (item && item.code === "SIM-30" && pricing.happy_hour_open && simHappy) {
      return simHappy.price_rupees
    }
    return item ? item.price_rupees : ""
  }
  const chosenPackage = packages.find((item) => item.code === packageCode)
  const dueNow =
    mode === "PREPAID" && plan
      ? prepaidDue(hourlyShown, duration, plan.billing_increment_seconds, plan.minimum_duration_seconds)
      : mode === "PACKAGE_NOW"
        ? packagePrice(chosenPackage)
        : "0.00"

  useEffect(() => {
    setLookup("")
    setMatches([])
    setCustomer(null)
    setMode(station.device_type === "PC" ? "ACCOUNT_TIME" : "PACKAGE_NOW")
    setProductCode((timeProducts[0] && timeProducts[0].code) || "")
    setPackageCode(packages[0]?.code || "")
    setError("")
  }, [station.code])

  async function findCustomer() {
    setError("")
    setCustomer(null)
    setMatches([])
    try {
      const found = await api(`/customers/search?q=${encodeURIComponent(lookup)}`, { token })
      setMatches(found)
      if (found.length === 1) {
        setCustomer(found[0])
      }
      if (found.length === 0) {
        setError("No GD account for that search. They need to create one on the PC.")
      }
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  async function rechargeTime() {
    setBusy(true)
    setError("")
    try {
      const sold = await api(`/customers/${customer.id}/time`, {
        method: "POST",
        token,
        body: { product_code: productCode, payment_method: method },
      })
      setCustomer({
        ...customer,
        pc_time_remaining_seconds: (customer.pc_time_remaining_seconds || 0) + sold.seconds_remaining,
      })
      onNotice(`Recharged ${sold.product_code} for ${customer.display_name} · ₹${sold.amount_rupees}.`)
      await onStarted()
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

  async function start(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    const billingMode = station.device_type === "PC" ? "ACCOUNT_TIME" : mode === "PACKAGE_NOW" ? "PREPAID" : "PREPAID"
    const body = {
      station_code: station.code,
      billing_mode: billingMode,
      payment_method: Number(dueNow) > 0 ? method : null,
    }
    if (customer) {
      body.customer_id = customer.id
    }
    if (usesPackage) {
      body.package_code = packageCode
    }
    if (mode === "PREPAID") {
      body.duration_seconds = duration
    }
    if (hold) {
      body.reservation_id = hold.id
    }
    try {
      const started = await api("/sessions", { method: "POST", token, body })
      onNotice(`${station.code} started. Paid ₹${started.amount_paid_rupees}. Rate ₹${started.hourly_rate_rupees}/hour.`)
      await onStarted()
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
    <form className="stack" onSubmit={start}>
      <div>
        <p className="eyebrow">{station.code}</p>
        <h2>Start session</h2>
        <p>
          {hourlyShown ? `₹${hourlyShown} / hour` : "No hourly price"}
          {plan?.effective_label ? ` · ${plan.effective_label}` : ""}
        </p>
        <p>Used today {formatUse(usedSeconds(utilisation, station.code))}</p>
        {hold ? <p className="takings">Held for {hold.holder_name} until {hold.ends_at_local.slice(11, 16)}</p> : null}
      </div>
      <label>
        Mobile, name, or username
        <input value={lookup} onChange={(event) => setLookup(event.target.value)} />
      </label>
      <button className="secondary" type="button" onClick={findCustomer} disabled={lookup.trim().length < 2}>
        Find GD account
      </button>
      {matches.map((row) => (
        <button
          key={row.id}
          type="button"
          className={customer && customer.id === row.id ? "selected" : "secondary"}
          onClick={() => setCustomer(row)}
        >
          {row.display_name}
          {row.username ? ` · ${row.username}` : ""}
          {row.pc_time_remaining_seconds ? ` · ${Math.floor(row.pc_time_remaining_seconds / 60)} min` : ""}
        </button>
      ))}
      {customer ? (
        <p>
          {customer.display_name}
          {` · ${Math.floor((customer.pc_time_remaining_seconds || 0) / 60)} min left`}
        </p>
      ) : null}
      {customer && station.device_type === "PC" && timeProducts.length > 0 ? (
        <>
          <label>
            Add time
            <select value={productCode} onChange={(event) => setProductCode(event.target.value)}>
              {timeProducts.map((item) => (
                <option key={item.code} value={item.code}>
                  {offerLabel(item, venue?.currency_symbol)}
                </option>
              ))}
            </select>
          </label>
          <MethodPicker method={method} onChange={setMethod} wallet={false} venue={venue} />
          <button className="secondary" type="button" onClick={rechargeTime} disabled={busy || !productCode}>
            Take recharge
          </button>
        </>
      ) : null}
      {!customer ? <p>They need a GD account. Create it on the PC, then find it here.</p> : null}
      {packages.length > 0 ? (
        <label>
          Package
          <select value={packageCode} onChange={(event) => setPackageCode(event.target.value)}>
            {packages.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name} · ₹{packagePrice(item)}
                {item.code === "SIM-30" && pricing.happy_hour_open ? " · happy hour" : ""}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      {station.device_type === "PC" ? (
        <p>Assign this PC. The countdown starts when they sign in on play, if they have time.</p>
      ) : Number(dueNow) > 0 ? (
        <>
          <p className="money">Due now ₹{dueNow}</p>
          <MethodPicker method={method} onChange={setMethod} wallet={false} venue={venue} />
        </>
      ) : (
        <p>Choose a package.</p>
      )}
      {error ? <p className="error">{error}</p> : null}
      <button type="submit" disabled={busy || !customer || (packages.length > 0 && !packageCode)}>
        {station.device_type === "PC" ? "Assign PC" : "Start"}
      </button>
    </form>
  )
}

function StatusControls({ token, station, onChanged, onUnauthorized }) {
  const [reason, setReason] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const out = station.status === "MAINTENANCE" || station.status === "DISABLED"

  useEffect(() => {
    setReason("")
    setError("")
  }, [station.code, station.status])

  async function change(status) {
    setBusy(true)
    setError("")
    try {
      await api(`/stations/${station.code}/status`, {
        method: "POST",
        token,
        body: status === "AVAILABLE" ? { status } : { status, reason },
      })
      await onChanged()
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  if (station.status === "IN_SESSION") {
    return null
  }
  if (out) {
    return (
      <div className="stack">
        <button type="button" disabled={busy} onClick={() => change("AVAILABLE")}>
          Return to floor
        </button>
        {error ? <p className="error">{error}</p> : null}
      </div>
    )
  }
  if (station.status !== "AVAILABLE") {
    return null
  }
  return (
    <div className="stack">
      <label>
        Reason
        <input value={reason} onChange={(event) => setReason(event.target.value)} />
      </label>
      <div className="choices">
        <button type="button" disabled={busy || !reason.trim()} onClick={() => change("MAINTENANCE")}>
          Maintenance
        </button>
        <button type="button" disabled={busy || !reason.trim()} onClick={() => change("DISABLED")}>
          Disable
        </button>
      </div>
      {error ? <p className="error">{error}</p> : null}
    </div>
  )
}

function Receipt({ slip }) {
  return (
    <div className="receipt">
      <p className="eyebrow">Receipt</p>
      <p>
        {slip.station_code} · {slip.holder_name}
      </p>
      <p>
        {slip.started_at_local.slice(11, 16)}–{slip.ended_at_local.slice(11, 16)} · ₹{slip.hourly_rate_rupees}/hour
      </p>
      {slip.payments.map((payment, index) => (
        <p key={`${payment.method}-${index}`}>
          {payment.method} ₹{payment.amount_rupees}
        </p>
      ))}
      <p className="money">₹{slip.final_amount_rupees}</p>
    </div>
  )
}

function SessionPanel({ token, session, stations, sessions, timeProducts = [], venue, onChanged, onMoved, onUnauthorized, onNotice, onReceipt, utilisation, nowMs }) {
  const [extendFor, setExtendFor] = useState(1800)
  const [productCode, setProductCode] = useState((timeProducts[0] && timeProducts[0].code) || "")
  const [method, setMethod] = useState("CASH")
  const [moveTo, setMoveTo] = useState("")
  const [note, setNote] = useState("")
  const [lookup, setLookup] = useState("")
  const [matches, setMatches] = useState([])
  const [customer, setCustomer] = useState(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const current = stations.find((station) => station.code === session.station_code)
  const occupied = new Set(sessions.map((item) => item.station_code))
  const destinations = stations.filter(
    (station) =>
      station.is_billable &&
      station.status === "AVAILABLE" &&
      station.device_type === current?.device_type &&
      station.code !== session.station_code &&
      !occupied.has(station.code),
  )
  const elapsed = formatPlayClock(playedSeconds(session, nowMs))
  const balance = runningDue(session, nowMs)
  const billed = runningCharge(session, nowMs)

  const accountTime = session.billing_mode === "ACCOUNT_TIME"
  const extensionDue =
    session.billing_mode === "PREPAID" ? prepaidDue(session.hourly_rate_rupees, extendFor, 60, 0) : "0.00"

  useEffect(() => {
    setProductCode((current) => current || (timeProducts[0] && timeProducts[0].code) || "")
  }, [timeProducts])

  async function extendSession() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/sessions/${session.id}/extend`, {
        method: "POST",
        token,
        body: {
          duration_seconds: extendFor,
          payment_method: Number(extensionDue) > 0 ? method : null,
        },
      })
      onNotice(`Added time on ${session.station_code}. Paid ₹${updated.amount_paid_rupees}.`)
      await onChanged()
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

  async function rechargeTime() {
    if (!session.customer_id || !productCode) {
      return
    }
    setBusy(true)
    setError("")
    try {
      const sold = await api(`/customers/${session.customer_id}/time`, {
        method: "POST",
        token,
        body: { product_code: productCode, payment_method: method },
      })
      onNotice(`Recharged ${sold.product_code} for ${session.holder_name} · ₹${sold.amount_rupees}.`)
      await onChanged()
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

  useEffect(() => {
    setLookup("")
    setMatches([])
    setCustomer(null)
  }, [session.id])

  async function findCustomer() {
    setError("")
    setCustomer(null)
    setMatches([])
    try {
      const found = await api(`/customers/search?q=${encodeURIComponent(lookup)}`, { token })
      setMatches(found)
      if (found.length === 1) {
        setCustomer(found[0])
      }
      if (found.length === 0) {
        setError("No GD account for that search. They need to create one on the PC.")
      }
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  async function assignCustomer() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/sessions/${session.id}/player`, {
        method: "POST",
        token,
        body: { customer_id: customer.id },
      })
      onNotice(`Player on ${session.station_code} is ${updated.holder_name}.`)
      setLookup("")
      setMatches([])
      setCustomer(null)
      await onChanged()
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

  async function sendNote() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/sessions/${session.id}/message`, {
        method: "POST",
        token,
        body: { text: note },
      })
      onNotice(updated.player_message ? `Note on ${session.station_code}.` : `Note cleared on ${session.station_code}.`)
      setNote("")
      await onChanged()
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

  async function pauseSession() {
    setBusy(true)
    setError("")
    try {
      await api(`/sessions/${session.id}/pause`, { method: "POST", token })
      onNotice(`Paused ${session.station_code}.`)
      await onChanged()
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

  async function resumeSession() {
    setBusy(true)
    setError("")
    try {
      await api(`/sessions/${session.id}/resume`, { method: "POST", token })
      onNotice(`Resumed ${session.station_code}.`)
      await onChanged()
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

  async function lockPc() {
    setBusy(true)
    setError("")
    try {
      await api(`/sessions/${session.id}/lock`, { method: "POST", token })
      onNotice(`Locked ${session.station_code}. Time is still billed.`)
      await onChanged()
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

  async function unlockPc() {
    setBusy(true)
    setError("")
    try {
      await api(`/sessions/${session.id}/unlock`, { method: "POST", token })
      onNotice(`Unlocked ${session.station_code}.`)
      await onChanged()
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

  async function moveSession() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/sessions/${session.id}/move`, {
        method: "POST",
        token,
        body: { station_code: moveTo },
      })
      onNotice(`Moved to ${updated.station_code}. The bill is unchanged.`)
      onMoved(updated.station_code)
      setMoveTo("")
      await onChanged()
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

  async function endSession() {
    setBusy(true)
    setError("")
    try {
      const needsPayment = Number(balance) > 0
      await api(`/sessions/${session.id}/end`, {
        method: "POST",
        token,
        body: { payment_method: needsPayment ? method : null },
      })
      const slip = await api(`/sessions/${session.id}/receipt`, { token })
      onReceipt(slip)
      await onChanged()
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
    <div className="stack">
      <div>
        <p className="eyebrow">{session.station_code}</p>
        <h2>{session.holder_name || session.billing_mode.replaceAll("_", " ")}</h2>
        {session.holder_name ? <p>{session.billing_mode.replaceAll("_", " ")}</p> : null}
        {session.paused ? <p>Paused. Time is not billed.</p> : null}
        {session.screen_locked || session.player_locked ? <p>This PC is locked. Time is still billed.</p> : null}
        {isOvertime(session, nowMs) ? <p>Overtime</p> : null}
        {session.player_message ? <p>{session.player_message}</p> : null}
        {accountTime ? (
          <p>{playClockLine(session, nowMs)}</p>
        ) : (
          <p>
            {elapsed} · ₹{session.hourly_rate_rupees}/hour
            {session.package_code ? ` · ${session.package_code}` : ""}
          </p>
        )}
        <p>Used today {formatUse(usedSeconds(utilisation, session.station_code))}</p>
        {session.wallet_balance_rupees ? <p>Wallet ₹{session.wallet_balance_rupees}</p> : null}
      </div>
      {balance ? (
        <p className="money">
          Due ₹{balance}
          <small> of ₹{billed}</small>
        </p>
      ) : null}
      {accountTime && session.customer_id && timeProducts.length > 0 ? (
        <>
          <label>
            Add time
            <select value={productCode} onChange={(event) => setProductCode(event.target.value)}>
              {timeProducts.map((item) => (
                <option key={item.code} value={item.code}>
                  {offerLabel(item, venue?.currency_symbol)}
                </option>
              ))}
            </select>
          </label>
          <MethodPicker method={method} onChange={setMethod} wallet={false} venue={venue} />
          <button className="secondary" type="button" onClick={rechargeTime} disabled={busy || !productCode}>
            Take recharge
          </button>
        </>
      ) : null}
      {accountTime && session.customer_id && timeProducts.length === 0 ? <p>No recharge offers are set.</p> : null}
      {accountTime && !session.customer_id ? <p>This PC has no GD account to recharge.</p> : null}
      {!accountTime ? (
        <>
          <label>
            Add time
            <select value={extendFor} onChange={(event) => setExtendFor(Number(event.target.value))}>
              <option value={1800}>30 min{session.billing_mode === "PREPAID" ? ` · ₹${prepaidDue(session.hourly_rate_rupees, 1800, 60, 0)}` : ""}</option>
              <option value={3600}>1 hour{session.billing_mode === "PREPAID" ? ` · ₹${prepaidDue(session.hourly_rate_rupees, 3600, 60, 0)}` : ""}</option>
            </select>
          </label>
          {Number(extensionDue) > 0 || Number(balance) > 0 ? (
            <MethodPicker method={method} onChange={setMethod} wallet={Number(session.wallet_balance_rupees) > 0} venue={venue} />
          ) : null}
        </>
      ) : null}
      {destinations.length > 0 ? (
        <label>
          Move to
          <select value={moveTo} onChange={(event) => setMoveTo(event.target.value)}>
            <option value="">Choose a station</option>
            {destinations.map((station) => (
              <option key={station.code} value={station.code}>
                {station.code}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <label>
        Mobile, name, or username
        <input value={lookup} onChange={(event) => setLookup(event.target.value)} />
      </label>
      <button className="secondary" type="button" onClick={findCustomer} disabled={lookup.trim().length < 2}>
        Find customer
      </button>
      {matches.map((row) => (
        <button
          key={row.id}
          type="button"
          className={customer && customer.id === row.id ? "selected" : "secondary"}
          onClick={() => setCustomer(row)}
        >
          {row.display_name}
        </button>
      ))}
      <button className="secondary" type="button" onClick={assignCustomer} disabled={busy || !customer}>
        Assign customer
      </button>
      <label>
        Note to this PC
        <input value={note} onChange={(event) => setNote(event.target.value)} maxLength={200} />
      </label>
      {error ? <p className="error">{error}</p> : null}
      <button className="secondary" type="button" onClick={sendNote} disabled={busy || (!note.trim() && !session.player_message)}>
        {note.trim() ? "Send note" : "Clear note"}
      </button>
      {destinations.length > 0 ? (
        <button className="secondary" type="button" onClick={moveSession} disabled={busy || !moveTo}>
          Move session
        </button>
      ) : null}
      {session.paused ? (
        <button className="secondary" type="button" onClick={resumeSession} disabled={busy}>
          Resume
        </button>
      ) : (
        <button className="secondary" type="button" onClick={pauseSession} disabled={busy}>
          Pause
        </button>
      )}
      {current?.device_type === "PC" ? (
        session.screen_locked || session.player_locked ? (
          <button className="secondary" type="button" onClick={unlockPc} disabled={busy}>
            Unlock PC
          </button>
        ) : (
          <button className="secondary" type="button" onClick={lockPc} disabled={busy}>
            Lock PC
          </button>
        )
      ) : null}
      {accountTime ? null : (
        <button className="secondary" type="button" onClick={extendSession} disabled={busy}>
          {Number(extensionDue) > 0 ? `Add time · ₹${extensionDue}` : "Add time"}
        </button>
      )}
      <button type="button" onClick={endSession} disabled={busy}>
        {endButtonLabel(session, nowMs)}
      </button>
    </div>
  )
}

function MethodPicker({ method, onChange, wallet, venue }) {
  const cashMethods = methodChoices(venue)
  const options = wallet ? [...cashMethods, ["WALLET", "Wallet"]] : cashMethods
  return (
    <div className="choices">
      {options.map(([value, label]) => (
        <button key={value} type="button" className={method === value ? "selected" : ""} onClick={() => onChange(value)}>
          {label}
        </button>
      ))}
    </div>
  )
}

function SnackSale({ token, items, venue, session, onSold, onUnauthorized, onNotice }) {
  const [code, setCode] = useState((items[0] && items[0].code) || "")
  const [quantity, setQuantity] = useState("1")
  const [method, setMethod] = useState("CASH")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const chosen = items.find((item) => item.code === code)
  const symbol = venue?.currency_symbol || "₹"
  const due = chosen ? (Number(chosen.price_rupees) * Number(quantity || 0)).toFixed(2) : "0.00"

  useEffect(() => {
    setCode((current) => current || (items[0] && items[0].code) || "")
  }, [items])

  async function sell(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      const sold = await api("/pos/sales", {
        method: "POST",
        token,
        body: {
          item_code: code,
          quantity: Number(quantity),
          payment_method: method,
          session_id: session ? session.id : null,
        },
      })
      onNotice(`Sold ${sold.quantity} · ${sold.item_name} · ${symbol}${sold.amount_rupees}.`)
      await onSold()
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

  if (items.length === 0) {
    return null
  }

  return (
    <form className="stack" onSubmit={sell}>
      <h2>{session ? `Snacks for ${session.station_code}` : "Counter snacks"}</h2>
      <label>
        Item
        <select value={code} onChange={(event) => setCode(event.target.value)}>
          {items.map((item) => (
            <option key={item.code} value={item.code}>
              {item.name} · {symbol}
              {item.price_rupees}
            </option>
          ))}
        </select>
      </label>
      <label>
        Quantity
        <input type="number" min="1" max="20" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
      </label>
      <MethodPicker method={method} onChange={setMethod} wallet={Boolean(session?.customer_id && Number(session.wallet_balance_rupees) > 0)} venue={venue} />
      {error ? <p className="error">{error}</p> : null}
      <button type="submit" disabled={busy || !code}>
        Sell {symbol}
        {due}
      </button>
    </form>
  )
}

function coveringHold(holds, stationCode, nowMs) {
  return (holds || []).find((item) => {
    if (item.station_code !== stationCode) {
      return false
    }
    const start = Date.parse(item.starts_at_utc)
    const end = Date.parse(item.ends_at_utc)
    return start <= nowMs && end > nowMs
  })
}

function holdLine(holds, stationCode, nowMs) {
  const hold = coveringHold(holds, stationCode, nowMs) || (holds || []).find((item) => item.station_code === stationCode)
  return hold ? ` · Hold ${hold.holder_name}` : ""
}

function localInputValue(date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0")
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function HoldPanel({ token, station, holds, onChanged, onUnauthorized, onNotice }) {
  const [holder, setHolder] = useState("")
  const [starts, setStarts] = useState(() => localInputValue())
  const [hours, setHours] = useState("1")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    setHolder("")
    setStarts(localInputValue())
    setHours("1")
    setError("")
  }, [station.code])

  async function book(event) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      await api("/reservations", {
        method: "POST",
        token,
        body: {
          station_code: station.code,
          guest_label: holder,
          starts_at: new Date(starts).toISOString(),
          duration_seconds: Math.round(Number(hours) * 3600),
        },
      })
      onNotice(`${station.code} held for ${holder}.`)
      setHolder("")
      await onChanged()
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
      await api(`/reservations/${id}/cancel`, { method: "POST", token })
      onNotice("Hold cancelled.")
      await onChanged()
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
    <form className="stack" onSubmit={book}>
      <h2>Hold {station.code}</h2>
      <label>
        Guest name
        <input value={holder} onChange={(event) => setHolder(event.target.value)} />
      </label>
      <div className="row">
        <label>
          Starts
          <input type="datetime-local" value={starts} onChange={(event) => setStarts(event.target.value)} />
        </label>
        <label>
          Hours
          <input type="number" min="0.5" max="12" step="0.5" value={hours} onChange={(event) => setHours(event.target.value)} />
        </label>
      </div>
      {error ? <p className="error">{error}</p> : null}
      <button type="submit" disabled={busy || !holder.trim()}>
        Hold station
      </button>
      {holds.map((item) => (
        <div className="hold-row" key={item.id}>
          <p className="takings">
            {item.holder_name} · {item.starts_at_local.slice(11, 16)}–{item.ends_at_local.slice(11, 16)}
          </p>
          <button type="button" className="secondary" disabled={busy} onClick={() => cancel(item.id)}>
            Cancel
          </button>
        </div>
      ))}
    </form>
  )
}

function usedSeconds(utilisation, stationCode) {
  const row = utilisation?.stations?.find((item) => item.station_code === stationCode)
  return row ? row.occupied_seconds : 0
}

function formatUse(seconds) {
  const total = Math.max(0, seconds || 0)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }
  return `${minutes}m ${String(rest).padStart(2, "0")}s`
}

function takingsLine(takings) {
  const amounts = Object.fromEntries(takings.by_method.map((item) => [item.method, item.amount_rupees]))
  return `Today ₹${takings.total_rupees} · Cash ₹${amounts.CASH} · UPI ₹${amounts.UPI} · Card ₹${amounts.CARD}`
}

function shownRate(plan) {
  return plan.effective_hourly_rate_rupees || plan.hourly_rate_rupees
}

function planFor(plans, station) {
  const override = plans.find((plan) => plan.station_id === station.id && plan.is_active)
  if (override) {
    return override
  }
  return plans.find((plan) => plan.device_type === station.device_type && !plan.station_id && plan.is_active) || null
}

