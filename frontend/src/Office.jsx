import { useEffect, useState } from "react"

import { api } from "./api.js"

export function Office({ token, role, pricing, onReload, onUnauthorized }) {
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
        canWrite={canWritePrice}
        onReload={onReload}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <StaffList
        token={token}
        people={people}
        canWrite={canWriteStaff}
        onReload={reloadOffice}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <AuditLog rows={audit} />
    </section>
  )
}

function Prices({ token, pricing, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const plans = (pricing.plans || []).filter((plan) => !plan.station_id)
  const packages = pricing.packages || []

  return (
    <div className="group">
      <h2>Prices</h2>
      <p className="takings">A change applies to new sessions. Open sessions keep the rate they started with.</p>
      {plans.map((plan) => (
        <PriceRow
          key={plan.id}
          label={plan.name}
          amount={plan.hourly_rate_rupees}
          suffix="/hour"
          canWrite={canWrite}
          onSave={(value) =>
            savePrice(`/pricing/plans/${plan.id}`, { hourly_rate_rupees: value }, token, onReload, onUnauthorized, onNotice, onError)
          }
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
    </div>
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

function StaffList({ token, people, canWrite, onReload, onUnauthorized, onNotice, onError }) {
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
        <p key={person.id}>
          {person.display_name} · {person.username} · {person.role.replaceAll("_", " ")}
        </p>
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
