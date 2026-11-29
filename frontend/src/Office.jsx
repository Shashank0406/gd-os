import { useEffect, useState } from "react"

import { api } from "./api.js"

export function Office({ token, role, staffName, pricing, stations, onReload, onUnauthorized }) {
  const canWriteStaff = role === "SUPER_ADMIN"
  const canWritePrice = role === "SUPER_ADMIN"
  const [people, setPeople] = useState([])
  const [audit, setAudit] = useState([])
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  async function reloadOffice() {
    try {
      const [nextPeople, nextAudit] = await Promise.all([
        api("/staff", { token }),
        api("/audit", { token }),
      ])
      setPeople(nextPeople)
      setAudit(nextAudit)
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
    reloadOffice()
  }, [token])

  return (
    <section className="office">
      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="takings">{notice}</p> : null}
      <Prices
        token={token}
        pricing={pricing}
        stations={stations}
        canWrite={canWritePrice}
        onReload={async () => {
          await onReload()
          await reloadOffice()
        }}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <StaffList
        token={token}
        people={people}
        canWrite={canWriteStaff}
        staffName={staffName}
        onReload={reloadOffice}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <AuditLog rows={audit} />
    </section>
  )
}

function Prices({ token, pricing, stations, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const plans = (pricing.plans || []).filter((plan) => !plan.station_id)
  const packages = pricing.packages || []
  const billable = (stations || []).filter((station) => station.is_billable)

  return (
    <div className="group">
      <h2>Prices</h2>
      <p className="takings">A change applies to new sessions. Open sessions keep the rate they started with.</p>
      {plans.map((plan) => (
        <PlanRow
          key={plan.id}
          plan={plan}
          canWrite={canWrite}
          onSave={(body) => savePrice(`/pricing/plans/${plan.id}`, body, token, onReload, onUnauthorized, onNotice, onError)}
        />
      ))}
      {packages.map((item) => (
        <PriceRow
          key={item.id}
          label={item.name}
          amount={item.price_rupees}
          suffix=""
          canWrite={canWrite}
          onSave={(value) =>
            savePrice(`/pricing/packages/${item.id}`, { price_rupees: value }, token, onReload, onUnauthorized, onNotice, onError)
          }
        />
      ))}
      <h2>Station rates</h2>
      <p className="takings">A station can use its own hourly rate. Clear it to use the default again.</p>
      {billable.map((station) => (
        <StationRateRow
          key={station.id}
          station={station}
          plan={(pricing.plans || []).find((item) => item.station_id === station.id && item.is_active)}
          fallback={plans.find((item) => item.device_type === station.device_type)}
          canWrite={canWrite}
          onSave={(value) =>
            saveOverride(
              `/pricing/stations/${station.id}/override`,
              { hourly_rate_rupees: value },
              token,
              onReload,
              onUnauthorized,
              onNotice,
              onError,
            )
          }
          onClear={
            canWrite
              ? () =>
                  saveOverride(
                    `/pricing/stations/${station.id}/override/clear`,
                    undefined,
                    token,
                    onReload,
                    onUnauthorized,
                    onNotice,
                    onError,
                    `${station.code} uses the default rate again.`,
                  )
              : null
          }
        />
      ))}
    </div>
  )
}

function PlanRow({ plan, canWrite, onSave }) {
  const [rate, setRate] = useState(plan.hourly_rate_rupees)
  const [increment, setIncrement] = useState(String(plan.billing_increment_seconds))
  const [minimum, setMinimum] = useState(String(plan.minimum_duration_seconds))
  const [busy, setBusy] = useState(false)
  const unchanged =
    rate === plan.hourly_rate_rupees &&
    increment === String(plan.billing_increment_seconds) &&
    minimum === String(plan.minimum_duration_seconds)

  useEffect(() => {
    setRate(plan.hourly_rate_rupees)
    setIncrement(String(plan.billing_increment_seconds))
    setMinimum(String(plan.minimum_duration_seconds))
  }, [plan.id, plan.hourly_rate_rupees, plan.billing_increment_seconds, plan.minimum_duration_seconds])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave({
        hourly_rate_rupees: rate,
        billing_increment_seconds: Number(increment),
        minimum_duration_seconds: Number(minimum),
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="plan-row" onSubmit={submit}>
      <strong>{plan.name}</strong>
      <label>
        ₹ / hour
        <input value={rate} onChange={(event) => setRate(event.target.value)} disabled={!canWrite || busy} />
      </label>
      <label>
        Bill every (seconds)
        <input value={increment} onChange={(event) => setIncrement(event.target.value)} disabled={!canWrite || busy} />
      </label>
      <label>
        Minimum (seconds)
        <input value={minimum} onChange={(event) => setMinimum(event.target.value)} disabled={!canWrite || busy} />
      </label>
      {canWrite ? (
        <button type="submit" disabled={busy || unchanged}>
          Save
        </button>
      ) : null}
    </form>
  )
}

function PriceRow({ label, amount, suffix, canWrite, onSave }) {
  const [value, setValue] = useState(amount)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setValue(amount)
  }, [amount])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave(value)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="price-row" onSubmit={submit}>
      <span>
        {label}
        {suffix ? ` ${suffix}` : ""}
      </span>
      <input value={value} onChange={(event) => setValue(event.target.value)} disabled={!canWrite || busy} />
      {canWrite ? (
        <button type="submit" disabled={busy || value === amount}>
          Save
        </button>
      ) : null}
    </form>
  )
}

function StationRateRow({ station, plan, fallback, canWrite, onSave, onClear }) {
  const current = plan ? plan.hourly_rate_rupees : fallback ? fallback.hourly_rate_rupees : ""
  const [value, setValue] = useState(current)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setValue(current)
  }, [current])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave(value)
    } finally {
      setBusy(false)
    }
  }

  async function clear() {
    setBusy(true)
    try {
      await onClear()
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="override-row" onSubmit={submit}>
      <span>
        {station.code}
        {plan ? " · override" : ""}
      </span>
      <input value={value} onChange={(event) => setValue(event.target.value)} disabled={!canWrite || busy} />
      {canWrite ? (
        <button type="submit" disabled={busy || (plan ? value === plan.hourly_rate_rupees : value === current)}>
          Save
        </button>
      ) : null}
      {canWrite && plan && onClear ? (
        <button className="secondary" type="button" onClick={clear} disabled={busy}>
          Use default
        </button>
      ) : null}
    </form>
  )
}

async function saveOverride(path, body, token, onReload, onUnauthorized, onNotice, onError, notice) {
  try {
    await api(path, { method: "POST", token, body })
    onNotice(notice || "Price saved. New sessions use it.")
    await onReload()
  } catch (err) {
    if (err.status === 401) {
      onUnauthorized()
      return
    }
    onError(err.message)
  }
}

async function savePrice(path, body, token, onReload, onUnauthorized, onNotice, onError) {
  try {
    await api(path, { method: "PATCH", token, body })
    onNotice("Price saved. New sessions use it.")
    await onReload()
  } catch (err) {
    if (err.status === 401) {
      onUnauthorized()
      return
    }
    onError(err.message)
  }
}

function StaffList({ token, people, canWrite, staffName, onReload, onUnauthorized, onNotice, onError }) {
  const [username, setUsername] = useState("")
  const [displayName, setDisplayName] = useState("")
  const [password, setPassword] = useState("")
  const [role, setRole] = useState("CASHIER")
  const [busy, setBusy] = useState(false)

  async function addStaff(event) {
    event.preventDefault()
    setBusy(true)
    onError("")
    try {
      await api("/staff", {
        method: "POST",
        token,
        body: { username, display_name: displayName, password, role },
      })
      setUsername("")
      setDisplayName("")
      setPassword("")
      onNotice(`${username} was added as ${role.replaceAll("_", " ").toLowerCase()}.`)
      await onReload()
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      onError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="group">
      <h2>Staff</h2>
      {people.map((person) => (
        <StaffRow
          key={person.id}
          person={person}
          canWrite={canWrite}
          isSelf={person.username === staffName}
          onToggle={() =>
            setStaffActive(
              person,
              token,
              onReload,
              onUnauthorized,
              onNotice,
              onError,
            )
          }
        />
      ))}
      {canWrite ? (
        <form className="stack" onSubmit={addStaff}>
          <label>
            Username
            <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="off" />
          </label>
          <label>
            Display name
            <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
          </label>
          <label>
            Password
            <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" />
          </label>
          <div className="choices">
            {["CASHIER", "MANAGER"].map((name) => (
              <button key={name} type="button" className={role === name ? "selected" : ""} onClick={() => setRole(name)}>
                {name === "CASHIER" ? "Cashier" : "Manager"}
              </button>
            ))}
          </div>
          <button type="submit" disabled={busy || !username || !displayName || password.length < 8}>
            Add staff
          </button>
        </form>
      ) : null}
    </div>
  )
}

function StaffRow({ person, canWrite, isSelf, onToggle }) {
  const [busy, setBusy] = useState(false)
  const status = person.is_active ? "Active" : "Inactive"

  async function submit() {
    setBusy(true)
    try {
      await onToggle()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="staff-row">
      <p>
        {person.display_name} · {person.username} · {person.role.replaceAll("_", " ")} · {status}
      </p>
      {canWrite && !isSelf ? (
        <button type="button" onClick={submit} disabled={busy}>
          {person.is_active ? "Deactivate" : "Reactivate"}
        </button>
      ) : null}
    </div>
  )
}

async function setStaffActive(person, token, onReload, onUnauthorized, onNotice, onError) {
  const path = person.is_active ? `/staff/${person.id}/deactivate` : `/staff/${person.id}/reactivate`
  try {
    await api(path, { method: "POST", token })
    onNotice(person.is_active ? `${person.username} can no longer sign in.` : `${person.username} can sign in again.`)
    await onReload()
  } catch (err) {
    if (err.status === 401) {
      onUnauthorized()
      return
    }
    onError(err.message)
  }
}

function AuditLog({ rows }) {
  return (
    <div className="group">
      <h2>Audit</h2>
      {rows.slice(0, 20).map((row) => (
        <p key={row.id}>
          {(row.created_at_local || row.created_at).slice(11, 16)} · {row.actor_username || "system"} · {row.action}
          {row.detail ? ` · ${row.detail}` : ""}
        </p>
      ))}
    </div>
  )
}
