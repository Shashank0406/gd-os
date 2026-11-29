import { useEffect, useMemo, useRef, useState } from "react"

import { api } from "./api.js"
import {
  endButtonLabel,
  floorOccupancy,
  formatPlayClock,
  isOvertime,
  overtimeCue,
  playedSeconds,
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
        <p className="eyebrow">Gamers District</p>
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
  const [reservations, setReservations] = useState([])
  const [memberships, setMemberships] = useState([])
  const [role, setRole] = useState("")
  const [screen, setScreen] = useState("floor")
  const [nowMs, setNowMs] = useState(() => Date.now())
  const [floorQuery, setFloorQuery] = useState("")
  const [floorFilter, setFloorFilter] = useState("all")
  const overtimeSeen = useRef(null)

  async function reload() {
    try {
      const [nextStations, nextSessions, nextPricing, nextTakings, nextReservations, nextUse, nextMemberships] = await Promise.all([
        api("/stations", { token }),
        api("/sessions/active", { token }),
        api("/pricing", { token }),
        api("/reports/takings", { token }),
        api("/reservations", { token }),
        api("/reports/utilisation", { token }),
        api("/memberships", { token }),
      ])
      setStations(nextStations)
      setSessions(nextSessions)
      setPricing(nextPricing)
      setTakings(nextTakings)
      setReservations(nextReservations)
      setUtilisation(nextUse)
      setMemberships(nextMemberships)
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
    const timer = setInterval(reload, 10000)
    return () => {
      stopped = true
      clearInterval(timer)
    }
  }, [token])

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
    <main className="desk">
      <section className="floor">
        <div className="top">
          <div>
            <p className="eyebrow">Gamers District</p>
            <h1>{screen === "office" ? "Office" : "Floor"}</h1>
            {screen === "floor" && takings ? <p className="takings">{takingsLine(takings)}</p> : null}
            {screen === "floor" && utilisation ? <p className="takings">Used today {formatUse(utilisation.occupied_seconds)}</p> : null}
            {screen === "floor" ? (
              <p className="takings">
                In session {occupancy.busy} of {occupancy.total}
              </p>
            ) : null}
            {screen === "floor" ? (
              <label>
                Find on floor
                <input
                  value={floorQuery}
                  onChange={(event) => setFloorQuery(event.target.value)}
                  placeholder="Name or station"
                />
              </label>
            ) : null}
            {screen === "floor" ? (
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
            ) : null}
          </div>
          <div className="choices">
            {canOffice ? (
              <>
                <button type="button" className={screen === "floor" ? "selected" : ""} onClick={() => setScreen("floor")}>
                  Floor
                </button>
                <button type="button" className={screen === "office" ? "selected" : ""} onClick={() => setScreen("office")}>
                  Office
                </button>
              </>
            ) : null}
            <span>{staffName}</span>
            <button className="secondary" type="button" onClick={onSignOut}>
              Sign out
            </button>
          </div>
        </div>
        {error ? <p className="error">{error}</p> : null}
        {screen === "office" && canOffice ? (
          <Office
            token={token}
            role={role}
            staffName={staffName}
            pricing={pricing}
            memberships={memberships}
            stations={stations}
            onReload={reload}
            onUnauthorized={onUnauthorized}
          />
        ) : null}
        {screen === "floor"
          ? GROUPS.map(([deviceType, label]) => {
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
                    <small>{tileLabel(station, sessions, nowMs)}</small>
                  </button>
                ))}
              </div>
            </div>
          )
        })
          : null}
        {screen === "floor" &&
        stations.filter((station) => tileShown(station, sessions, floorFilter, nowMs)).length === 0 ? (
          <p>No stations in this view.</p>
        ) : null}
      </section>
      {screen === "floor" ? (
      <section className="panel">
        {!selected ? <p>Select a station.</p> : null}
        {selected && !selected.is_billable ? <p>{selected.code} is the cashier workstation. It is not billed.</p> : null}
        {selected && selected.is_billable && active ? (
          <SessionPanel
            token={token}
            session={active}
            stations={stations}
            sessions={sessions}
            onChanged={reload}
            onMoved={setSelectedCode}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
            onReceipt={setReceipt}
            utilisation={utilisation}
            nowMs={nowMs}
          />
        ) : null}
        {selected && selected.is_billable && !active && selected.status === "AVAILABLE" ? (
          <StartPanel
            token={token}
            station={selected}
            pricing={pricing}
            memberships={memberships}
            reservations={reservations.filter((item) => item.station_code === selected.code)}
            onStarted={reload}
            onUnauthorized={onUnauthorized}
            onNotice={setNotice}
            utilisation={utilisation}
          />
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
      ) : null}
    </main>
  )
}

function StartPanel({ token, station, pricing, memberships, reservations, utilisation, onStarted, onUnauthorized, onNotice }) {
  const [who, setWho] = useState("guest")
  const [guestLabel, setGuestLabel] = useState("")
  const [lookup, setLookup] = useState("")
  const [matches, setMatches] = useState([])
  const [customer, setCustomer] = useState(null)
  const [walkInName, setWalkInName] = useState("")
  const [mode, setMode] = useState("POSTPAID")
  const [packageCode, setPackageCode] = useState("")
  const [duration, setDuration] = useState(3600)
  const [method, setMethod] = useState("CASH")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [holdName, setHoldName] = useState("")
  const [topUpAmount, setTopUpAmount] = useState("100.00")

  const plan = useMemo(() => planFor(pricing.plans, station), [pricing.plans, station])
  const packages = pricing.packages.filter((item) => item.device_type === station.device_type && item.is_active)
  const usesPackage = mode === "PACKAGE_NOW" || mode === "PACKAGE_LATER"
  const memberPlan = (memberships || []).find((item) => item.code === "MEMBER")
  const memberRate = who === "customer" ? memberHourly(customer, station.device_type) : ""
  const hourlyShown = memberRate || (plan ? shownRate(plan) : "")
  const dueNow =
    mode === "PREPAID" && plan
      ? prepaidDue(hourlyShown, duration, plan.billing_increment_seconds, plan.minimum_duration_seconds)
      : mode === "PACKAGE_NOW"
        ? packages.find((item) => item.code === packageCode)?.price_rupees || ""
        : "0.00"

  useEffect(() => {
    setGuestLabel("")
    setLookup("")
    setMatches([])
    setCustomer(null)
    setWalkInName("")
    setMode("POSTPAID")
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
        setError("No account for that search. Add a walk-in below.")
      }
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  async function createWalkIn() {
    setBusy(true)
    setError("")
    try {
      const created = await api("/customers", {
        method: "POST",
        token,
        body: { display_name: walkInName, mobile: lookup },
      })
      setCustomer(created)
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

  async function sellMembership() {
    setBusy(true)
    setError("")
    try {
      const sold = await api(`/customers/${customer.id}/memberships`, {
        method: "POST",
        token,
        body: { plan_code: memberPlan.code, payment_method: method },
      })
      setCustomer({
        ...customer,
        membership_name: sold.plan_name,
        membership_ends_at_utc: sold.ends_at_utc,
        membership_pc_hourly_rate_rupees: customer.membership_pc_hourly_rate_rupees || sold.pc_hourly_rate_rupees,
        membership_ps5_hourly_rate_rupees: customer.membership_ps5_hourly_rate_rupees || sold.ps5_hourly_rate_rupees,
        membership_sim_hourly_rate_rupees: customer.membership_sim_hourly_rate_rupees || sold.sim_hourly_rate_rupees,
      })
      onNotice(
        `${customer.membership_name ? "Renewed" : "Sold"} ${sold.plan_name} to ${customer.display_name} for ₹${sold.price_rupees}.`,
      )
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

  async function topUpWallet() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/customers/${customer.id}/wallet`, {
        method: "POST",
        token,
        body: { amount_rupees: topUpAmount, payment_method: method === "WALLET" ? "CASH" : method },
      })
      setCustomer({ ...customer, wallet_balance_rupees: updated.wallet_balance_rupees })
      onNotice(`Wallet for ${customer.display_name} is ₹${updated.wallet_balance_rupees}.`)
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
    const billingMode = mode === "PACKAGE_LATER" ? "POSTPAID" : mode === "PACKAGE_NOW" ? "PREPAID" : mode
    const body = {
      station_code: station.code,
      billing_mode: billingMode,
      payment_method: Number(dueNow) > 0 ? method : null,
    }
    if (who === "guest") {
      body.guest_label = guestLabel
    } else if (customer) {
      body.customer_id = customer.id
    }
    if (usesPackage) {
      body.package_code = packageCode
    }
    if (mode === "PREPAID") {
      body.duration_seconds = duration
    }
    const held = coveringReservation(reservations)
    if (held) {
      body.reservation_id = held.id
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

  async function reserveNow() {
    setBusy(true)
    setError("")
    try {
      const booked = await api("/reservations", {
        method: "POST",
        token,
        body: {
          station_code: station.code,
          guest_label: holdName,
          starts_at: new Date().toISOString(),
          duration_seconds: 1800,
        },
      })
      onNotice(`${station.code} reserved for ${booked.holder_name} until ${booked.ends_at_local}.`)
      setHoldName("")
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

  async function cancelHold(reservation) {
    setBusy(true)
    setError("")
    try {
      await api(`/reservations/${reservation.id}/cancel`, { method: "POST", token })
      onNotice(`${station.code} reservation for ${reservation.holder_name} cancelled.`)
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

  const held = coveringReservation(reservations)

  return (
    <form className="stack" onSubmit={start}>
      <div>
        <p className="eyebrow">{station.code}</p>
        <h2>Start session</h2>
        <p>
          {hourlyShown ? `₹${hourlyShown} / hour` : "No hourly price"}
          {customer?.membership_name && memberRate ? ` · ${customer.membership_name}` : ""}
          {plan?.effective_label && !customer?.membership_name ? ` · ${plan.effective_label}` : ""}
        </p>
        <p>Used today {formatUse(usedSeconds(utilisation, station.code))}</p>
        {held ? <p>Reserved now for {held.holder_name}.</p> : null}
      </div>
      <label>
        Hold for
        <input value={holdName} onChange={(event) => setHoldName(event.target.value)} />
      </label>
      <button className="secondary" type="button" onClick={reserveNow} disabled={busy || !holdName.trim()}>
        Reserve 30 min from now
      </button>
      {reservations.map((reservation) => (
        <p key={reservation.id}>
          {reservation.holder_name} · {reservation.starts_at_local.slice(11, 16)}–{reservation.ends_at_local.slice(11, 16)}{" "}
          <button className="secondary" type="button" onClick={() => cancelHold(reservation)} disabled={busy}>
            Cancel
          </button>
        </p>
      ))}
      <div className="choices">
        <button type="button" className={who === "guest" ? "selected" : ""} onClick={() => setWho("guest")}>
          Guest
        </button>
        <button type="button" className={who === "customer" ? "selected" : ""} onClick={() => setWho("customer")}>
          Customer
        </button>
      </div>
      {who === "guest" ? (
        <label>
          Guest name
          <input value={guestLabel} onChange={(event) => setGuestLabel(event.target.value)} />
        </label>
      ) : (
        <>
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
              {row.username ? ` · ${row.username}` : ""}
              {row.membership_name ? " · Member" : ""}
            </button>
          ))}
          {customer ? (
            <p>
              {customer.display_name}
              {customer.membership_name ? ` · ${customer.membership_name}` : ""}
              {` · Wallet ₹${customer.wallet_balance_rupees || "0.00"}`}
            </p>
          ) : null}
          {customer ? (
            <>
              <label>
                Top up
                <input value={topUpAmount} onChange={(event) => setTopUpAmount(event.target.value)} />
              </label>
              <button className="secondary" type="button" onClick={topUpWallet} disabled={busy || !Number(topUpAmount)}>
                Top up wallet
              </button>
            </>
          ) : null}
          {customer && memberPlan ? (
            <button className="secondary" type="button" onClick={sellMembership} disabled={busy}>
              {customer.membership_name ? "Renew" : "Sell"} {memberPlan.name} · ₹{memberPlan.price_rupees}
            </button>
          ) : null}
          {!customer ? (
            <>
              <label>
                Walk-in name
                <input value={walkInName} onChange={(event) => setWalkInName(event.target.value)} />
              </label>
              <button className="secondary" type="button" onClick={createWalkIn} disabled={busy || !walkInName || lookup.replace(/\D/g, "").length < 10}>
                Save walk-in
              </button>
            </>
          ) : null}
        </>
      )}
      <div className="choices">
        <button type="button" className={mode === "POSTPAID" ? "selected" : ""} onClick={() => setMode("POSTPAID")}>
          Postpaid
        </button>
        <button type="button" className={mode === "PREPAID" ? "selected" : ""} onClick={() => setMode("PREPAID")}>
          Prepaid
        </button>
        {packages.length > 0 ? (
          <>
            <button type="button" className={mode === "PACKAGE_NOW" ? "selected" : ""} onClick={() => setMode("PACKAGE_NOW")}>
              Package now
            </button>
            <button type="button" className={mode === "PACKAGE_LATER" ? "selected" : ""} onClick={() => setMode("PACKAGE_LATER")}>
              Package later
            </button>
          </>
        ) : null}
        <button type="button" className={mode === "FREE_PLAY" ? "selected" : ""} onClick={() => setMode("FREE_PLAY")}>
          Free
        </button>
      </div>
      {mode === "PREPAID" ? (
        <label>
          Time
          <select value={duration} onChange={(event) => setDuration(Number(event.target.value))}>
            {DURATIONS.map(([seconds, label]) => (
              <option key={seconds} value={seconds}>
                {label}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      {usesPackage ? (
        <label>
          Package
          <select value={packageCode} onChange={(event) => setPackageCode(event.target.value)}>
            {packages.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name} · ₹{item.price_rupees}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      {Number(dueNow) > 0 ? (
        <>
          <p className="money">Due now ₹{dueNow}</p>
          <MethodPicker method={method} onChange={setMethod} wallet={Number(customer?.wallet_balance_rupees) > 0} />
        </>
      ) : (
        <p>Collected at the end, from the price saved when this session starts.</p>
      )}
      {customer && (memberPlan || Number(topUpAmount) > 0) && Number(dueNow) <= 0 ? (
        <MethodPicker method={method} onChange={setMethod} wallet={Number(customer.wallet_balance_rupees) > 0} />
      ) : null}
      {error ? <p className="error">{error}</p> : null}
      <button type="submit" disabled={busy || (who === "guest" ? !guestLabel.trim() : !customer) || (usesPackage && !packageCode)}>
        Start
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

function SessionPanel({ token, session, stations, sessions, onChanged, onMoved, onUnauthorized, onNotice, onReceipt, utilisation, nowMs }) {
  const [extendFor, setExtendFor] = useState(1800)
  const [method, setMethod] = useState("CASH")
  const [moveTo, setMoveTo] = useState("")
  const [note, setNote] = useState("")
  const [playerName, setPlayerName] = useState(session.guest_label || "")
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

  const extensionDue =
    session.billing_mode === "PREPAID" ? prepaidDue(session.hourly_rate_rupees, extendFor, 60, 0) : "0.00"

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

  useEffect(() => {
    setPlayerName(session.guest_label || "")
    setLookup("")
    setMatches([])
    setCustomer(null)
  }, [session.id, session.guest_label])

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
        setError("No account for that search.")
      }
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  async function saveGuestName() {
    setBusy(true)
    setError("")
    try {
      const updated = await api(`/sessions/${session.id}/player`, {
        method: "POST",
        token,
        body: { guest_label: playerName },
      })
      onNotice(`Player on ${session.station_code} is ${updated.holder_name}.`)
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
        {session.screen_locked ? <p>This PC is locked. Time is still billed.</p> : null}
        {isOvertime(session, nowMs) ? <p>Overtime</p> : null}
        {session.player_message ? <p>{session.player_message}</p> : null}
        <p>
          {elapsed} · ₹{session.hourly_rate_rupees}/hour
          {session.package_code ? ` · ${session.package_code}` : ""}
        </p>
        <p>Used today {formatUse(usedSeconds(utilisation, session.station_code))}</p>
        {session.wallet_balance_rupees ? <p>Wallet ₹{session.wallet_balance_rupees}</p> : null}
      </div>
      {balance ? (
        <p className="money">
          Due ₹{balance}
          <small> of ₹{billed}</small>
        </p>
      ) : null}
      <label>
        Add time
        <select value={extendFor} onChange={(event) => setExtendFor(Number(event.target.value))}>
          <option value={1800}>30 min{session.billing_mode === "PREPAID" ? ` · ₹${prepaidDue(session.hourly_rate_rupees, 1800, 60, 0)}` : ""}</option>
          <option value={3600}>1 hour{session.billing_mode === "PREPAID" ? ` · ₹${prepaidDue(session.hourly_rate_rupees, 3600, 60, 0)}` : ""}</option>
        </select>
      </label>
      {Number(extensionDue) > 0 || Number(balance) > 0 ? (
        <MethodPicker method={method} onChange={setMethod} wallet={Number(session.wallet_balance_rupees) > 0} />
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
        Player name
        <input value={playerName} onChange={(event) => setPlayerName(event.target.value)} maxLength={80} />
      </label>
      <button className="secondary" type="button" onClick={saveGuestName} disabled={busy || !playerName.trim()}>
        Save name
      </button>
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
        session.screen_locked ? (
          <button className="secondary" type="button" onClick={unlockPc} disabled={busy}>
            Unlock PC
          </button>
        ) : (
          <button className="secondary" type="button" onClick={lockPc} disabled={busy}>
            Lock PC
          </button>
        )
      ) : null}
      <button className="secondary" type="button" onClick={extendSession} disabled={busy}>
        {Number(extensionDue) > 0 ? `Add time · ₹${extensionDue}` : "Add time"}
      </button>
      <button type="button" onClick={endSession} disabled={busy}>
        {endButtonLabel(session, nowMs)}
      </button>
    </div>
  )
}

function MethodPicker({ method, onChange, wallet }) {
  const options = wallet ? [...METHODS, ["WALLET", "Wallet"]] : METHODS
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

function coveringReservation(reservations) {
  const now = Date.now()
  return reservations.find((item) => Date.parse(item.starts_at_utc) <= now && now < Date.parse(item.ends_at_utc))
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

