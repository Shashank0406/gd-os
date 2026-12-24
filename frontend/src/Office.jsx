import { useEffect, useState } from "react"

import { api } from "./api.js"
import { BookingQr } from "./BookingQr.jsx"
import { Ops } from "./Ops.jsx"
import { Reports } from "./Reports.jsx"

export function Office({ token, role, staffName, pricing, stations, venue, onReload, onUnauthorized }) {
  const canWriteStaff = role === "SUPER_ADMIN"
  const canWritePrice = role === "SUPER_ADMIN"
  const canPair = role === "SUPER_ADMIN" || role === "MANAGER"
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
      <Reports token={token} venue={venue} onUnauthorized={onUnauthorized} />
      <Ops token={token} onUnauthorized={onUnauthorized} />
      <BookingQr />
      <VenueCard
        token={token}
        venue={venue}
        canWrite={canWritePrice}
        onReload={onReload}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <StationSetup
        token={token}
        canWrite={canPair}
        onReload={onReload}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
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
      <PlayHome
        token={token}
        canWrite={canWritePrice}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <PosCatalog
        token={token}
        canWrite={canWritePrice}
        venue={venue}
        onUnauthorized={onUnauthorized}
        onNotice={setNotice}
        onError={setError}
      />
      <PcPairing
        token={token}
        stations={stations}
        canWrite={canPair}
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
  const packages = (pricing.packages || []).filter((item) => item.is_active)
  const billable = (stations || []).filter((station) => station.is_billable)

  return (
    <div className="group">
      <h2>Prices</h2>
      <p className="takings">A change applies to new sessions. Open sessions keep the rate they started with.</p>
      {plans.map((plan) => (
        <div key={plan.id}>
          <PlanRow
            plan={plan}
            canWrite={canWrite}
            onSave={(body) => savePrice(`/pricing/plans/${plan.id}`, body, token, onReload, onUnauthorized, onNotice, onError)}
          />
          <PeakWindows
            token={token}
            plan={plan}
            schedules={(pricing.schedules || []).filter((item) => item.pricing_plan_id === plan.id && item.is_active)}
            canWrite={canWrite}
            onReload={onReload}
            onUnauthorized={onUnauthorized}
            onNotice={onNotice}
            onError={onError}
          />
        </div>
      ))}
      <h2>PC time</h2>
      <p className="takings">A recharge credits the GD account. Play is not billed by the minute.</p>
      {(pricing.time_products || []).map((item) => (
        <div key={item.id}>
          <PriceRow
            label={item.name}
            amount={item.price_rupees}
            suffix=""
            canWrite={canWrite}
            onSave={(value) =>
              savePrice(`/time-products/${item.id}`, { price_rupees: value }, token, onReload, onUnauthorized, onNotice, onError)
            }
          />
          {item.code === "PC-1H" || item.happy_hour_price_rupees ? (
            <HappyHourRow
              item={item}
              canWrite={canWrite}
              onSave={(body) => savePrice(`/time-products/${item.id}`, body, token, onReload, onUnauthorized, onNotice, onError)}
            />
          ) : null}
        </div>
      ))}
      <h2>Packages</h2>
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

function PlayHome({ token, canWrite, onUnauthorized, onNotice, onError }) {
  const [rows, setRows] = useState([])
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const [group, setGroup] = useState("games")
  const [blurb, setBlurb] = useState("")
  const [launchUri, setLaunchUri] = useState("")
  const [launchKind, setLaunchKind] = useState("protocol")
  const [accountMode, setAccountMode] = useState("own")
  const [executablePath, setExecutablePath] = useState("")
  const [busy, setBusy] = useState(false)
  const [venueLauncher, setVenueLauncher] = useState("steam")
  const [venueLabel, setVenueLabel] = useState("")
  const [venueSecret, setVenueSecret] = useState("")
  const [venueRows, setVenueRows] = useState([])
  const [cleanupRows, setCleanupRows] = useState([])
  const [cleanupKind, setCleanupKind] = useState("process")
  const [cleanupValue, setCleanupValue] = useState("")

  async function reload() {
    try {
      setRows(await api("/play-apps", { token }))
      setVenueRows(await api("/play-apps/venue-accounts", { token }))
      setCleanupRows(await api("/play-apps/cleanup-rules", { token }))
      onError("")
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      onError(err.message)
    }
  }

  useEffect(() => {
    reload()
  }, [token])

  async function add(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api("/play-apps", {
        token,
        method: "POST",
        body: {
          code,
          name,
          group,
          blurb,
          launch_uri: launchUri,
          launch_kind: launchKind,
          account_mode: accountMode,
          executable_path: executablePath,
        },
      })
      setCode("")
      setName("")
      setBlurb("")
      setLaunchUri("")
      onNotice(`${name} is on the play home.`)
      await reload()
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
      <h2>Play home</h2>
      <p className="takings">Tiles on the PC home. Hide a title instead of deleting it so old launches still resolve.</p>
      {rows.map((item) => (
        <PlayAppRow
          key={item.id}
          item={item}
          canWrite={canWrite}
          onSave={async (body) => {
            await savePlayApp(`/play-apps/${item.id}`, body, token, reload, onUnauthorized, onNotice, onError)
          }}
        />
      ))}
      {canWrite ? (
        <form className="play-app-row" onSubmit={add}>
          <label>
            Code
            <input value={code} onChange={(event) => setCode(event.target.value)} required />
          </label>
          <label>
            Name
            <input value={name} onChange={(event) => setName(event.target.value)} required />
          </label>
          <label>
            Group
            <select value={group} onChange={(event) => setGroup(event.target.value)}>
              <option value="games">games</option>
              <option value="apps">apps</option>
            </select>
          </label>
          <label>
            Blurb
            <input value={blurb} onChange={(event) => setBlurb(event.target.value)} required />
          </label>
          <label>
            Launch URI
            <input value={launchUri} onChange={(event) => setLaunchUri(event.target.value)} required={launchKind === "protocol"} />
          </label>
          <label>
            Kind
            <select value={launchKind} onChange={(event) => setLaunchKind(event.target.value)}>
              <option value="protocol">protocol</option>
              <option value="executable">executable</option>
            </select>
          </label>
          <label>
            Account
            <select value={accountMode} onChange={(event) => setAccountMode(event.target.value)}>
              <option value="own">Own Account</option>
              <option value="just_play">Just Play</option>
            </select>
          </label>
          <label>
            Executable
            <input value={executablePath} onChange={(event) => setExecutablePath(event.target.value)} />
          </label>
          <button type="submit" disabled={busy}>
            Add
          </button>
        </form>
      ) : null}
      <h2>Venue accounts</h2>
      <p className="takings">Just Play reserves a desk account. The password stays on the server. The player is told to ask the desk.</p>
      {venueRows.map((item) => (
        <p key={item.id} className="takings">
          {item.launcher} · {item.label} · {item.status}
          {item.station_code ? ` · ${item.station_code}` : ""}
        </p>
      ))}
      {canWrite ? (
        <form
          className="play-app-row"
          onSubmit={async (event) => {
            event.preventDefault()
            setBusy(true)
            try {
              await api("/play-apps/venue-accounts", {
                token,
                method: "POST",
                body: { launcher: venueLauncher, label: venueLabel, secret: venueSecret },
              })
              setVenueLabel("")
              setVenueSecret("")
              onNotice(`${venueLabel} is in the venue pool.`)
              await reload()
            } catch (err) {
              if (err.status === 401) {
                onUnauthorized()
                return
              }
              onError(err.message)
            } finally {
              setBusy(false)
            }
          }}
        >
          <label>
            Launcher
            <select value={venueLauncher} onChange={(event) => setVenueLauncher(event.target.value)}>
              <option value="steam">steam</option>
              <option value="epic">epic</option>
              <option value="riot">riot</option>
              <option value="battlenet">battlenet</option>
              <option value="ea">ea</option>
            </select>
          </label>
          <label>
            Label
            <input value={venueLabel} onChange={(event) => setVenueLabel(event.target.value)} required />
          </label>
          <label>
            Secret
            <input type="password" value={venueSecret} onChange={(event) => setVenueSecret(event.target.value)} required />
          </label>
          <button type="submit" disabled={busy}>
            Store
          </button>
        </form>
      ) : null}
      <h2>Session cleanup</h2>
      <p className="takings">
        Name a process to close, or one player temp folder to clear. Documents and AppData themselves are refused.
      </p>
      {cleanupRows.map((item) => (
        <p key={item.id} className="takings">
          {item.kind} · {item.value}
        </p>
      ))}
      {canWrite ? (
        <form
          className="play-app-row"
          onSubmit={async (event) => {
            event.preventDefault()
            setBusy(true)
            try {
              await api("/play-apps/cleanup-rules", {
                token,
                method: "POST",
                body: { kind: cleanupKind, value: cleanupValue },
              })
              setCleanupValue("")
              onNotice("Cleanup rule saved.")
              await reload()
            } catch (err) {
              if (err.status === 401) {
                onUnauthorized()
                return
              }
              onError(err.message)
            } finally {
              setBusy(false)
            }
          }}
        >
          <label>
            Kind
            <select value={cleanupKind} onChange={(event) => setCleanupKind(event.target.value)}>
              <option value="process">process</option>
              <option value="directory">directory</option>
            </select>
          </label>
          <label>
            Value
            <input value={cleanupValue} onChange={(event) => setCleanupValue(event.target.value)} required />
          </label>
          <button type="submit" disabled={busy}>
            Add rule
          </button>
        </form>
      ) : null}
    </div>
  )
}

function PlayAppRow({ item, canWrite, onSave }) {
  const [name, setName] = useState(item.name)
  const [group, setGroup] = useState(item.group)
  const [blurb, setBlurb] = useState(item.blurb)
  const [launchUri, setLaunchUri] = useState(item.launch_uri)
  const [genre, setGenre] = useState(item.genre || "")
  const [publisher, setPublisher] = useState(item.publisher || "")
  const [executablePath, setExecutablePath] = useState(item.executable_path || "")
  const [processName, setProcessName] = useState(item.process_name || "")
  const [launchKind, setLaunchKind] = useState(item.launch_kind || "protocol")
  const [accountMode, setAccountMode] = useState(item.account_mode || "own")
  const [saveAllowlist, setSaveAllowlist] = useState(item.save_allowlist || "")
  const [busy, setBusy] = useState(false)
  const unchanged =
    name === item.name &&
    group === item.group &&
    blurb === item.blurb &&
    launchUri === item.launch_uri &&
    genre === (item.genre || "") &&
    publisher === (item.publisher || "") &&
    executablePath === (item.executable_path || "") &&
    processName === (item.process_name || "") &&
    launchKind === (item.launch_kind || "protocol") &&
    accountMode === (item.account_mode || "own") &&
    saveAllowlist === (item.save_allowlist || "")

  useEffect(() => {
    setName(item.name)
    setGroup(item.group)
    setBlurb(item.blurb)
    setLaunchUri(item.launch_uri)
    setGenre(item.genre || "")
    setPublisher(item.publisher || "")
    setExecutablePath(item.executable_path || "")
    setProcessName(item.process_name || "")
    setLaunchKind(item.launch_kind || "protocol")
    setAccountMode(item.account_mode || "own")
    setSaveAllowlist(item.save_allowlist || "")
  }, [
    item.id,
    item.name,
    item.group,
    item.blurb,
    item.launch_uri,
    item.genre,
    item.publisher,
    item.executable_path,
    item.process_name,
    item.launch_kind,
    item.account_mode,
    item.save_allowlist,
  ])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave({
        name,
        group,
        blurb,
        launch_uri: launchUri,
        genre,
        publisher,
        executable_path: executablePath,
        process_name: processName,
        launch_kind: launchKind,
        account_mode: accountMode,
        save_allowlist: saveAllowlist,
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="play-app-row" onSubmit={submit}>
      <p className="takings">{item.code}</p>
      <label>
        Name
        <input value={name} onChange={(event) => setName(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Group
        <select value={group} onChange={(event) => setGroup(event.target.value)} disabled={!canWrite}>
          <option value="games">games</option>
          <option value="apps">apps</option>
        </select>
      </label>
      <label>
        Blurb
        <input value={blurb} onChange={(event) => setBlurb(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Launch URI
        <input value={launchUri} onChange={(event) => setLaunchUri(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Genre
        <input value={genre} onChange={(event) => setGenre(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Publisher
        <input value={publisher} onChange={(event) => setPublisher(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Kind
        <select value={launchKind} onChange={(event) => setLaunchKind(event.target.value)} disabled={!canWrite}>
          <option value="protocol">protocol</option>
          <option value="executable">executable</option>
        </select>
      </label>
      <label>
        Account
        <select value={accountMode} onChange={(event) => setAccountMode(event.target.value)} disabled={!canWrite}>
          <option value="own">Own Account</option>
          <option value="just_play">Just Play</option>
        </select>
      </label>
      <label>
        Executable
        <input value={executablePath} onChange={(event) => setExecutablePath(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Process
        <input value={processName} onChange={(event) => setProcessName(event.target.value)} disabled={!canWrite} />
      </label>
      <label>
        Save folders
        <input value={saveAllowlist} onChange={(event) => setSaveAllowlist(event.target.value)} disabled={!canWrite} />
      </label>
      {canWrite ? (
        <>
          <button type="submit" disabled={busy || unchanged}>
            Save
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true)
              try {
                await onSave({ is_active: !item.is_active })
              } finally {
                setBusy(false)
              }
            }}
          >
            {item.is_active ? "Hide" : "Show"}
          </button>
        </>
      ) : (
        <p className="takings">{item.is_active ? "On home" : "Hidden"}</p>
      )}
    </form>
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

function PeakWindows({ token, plan, schedules, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const [label, setLabel] = useState("Weekday peak")
  const [days, setDays] = useState("1,2,3,4,5")
  const [start, setStart] = useState("18:00")
  const [end, setEnd] = useState("23:00")
  const [rate, setRate] = useState("200.00")
  const [busy, setBusy] = useState(false)

  async function addWindow(event) {
    event.preventDefault()
    setBusy(true)
    onError("")
    try {
      await api(`/pricing/plans/${plan.id}/schedules`, {
        method: "POST",
        token,
        body: {
          label,
          days_of_week: days.split(",").map((day) => Number(day)),
          start_local_time: start,
          end_local_time: end,
          hourly_rate_rupees: rate,
        },
      })
      onNotice("Peak window saved. New sessions use it while it is open.")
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

  async function removeWindow(schedule) {
    setBusy(true)
    onError("")
    try {
      await api(`/pricing/schedules/${schedule.id}/deactivate`, { method: "POST", token })
      onNotice(`${schedule.label} was removed. New sessions use the default rate.`)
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
    <div className="peak-block">
      {schedules.map((schedule) => (
        <p key={schedule.id} className="staff-row">
          <span>
            {schedule.label} · {schedule.start_local_time}–{schedule.end_local_time} · ₹{schedule.hourly_rate_rupees}
          </span>
          {canWrite ? (
            <button className="secondary" type="button" disabled={busy} onClick={() => removeWindow(schedule)}>
              Remove
            </button>
          ) : null}
        </p>
      ))}
      {canWrite ? (
        <form className="stack peak-form" onSubmit={addWindow}>
          <label>
            Peak name
            <input value={label} onChange={(event) => setLabel(event.target.value)} />
          </label>
          <div className="choices">
            {[
              ["1,2,3,4,5", "Weekdays"],
              ["6,7", "Weekend"],
              ["1,2,3,4,5,6,7", "Every day"],
            ].map(([value, name]) => (
              <button key={value} type="button" className={days === value ? "selected" : ""} onClick={() => setDays(value)}>
                {name}
              </button>
            ))}
          </div>
          <label>
            From
            <input type="time" value={start} onChange={(event) => setStart(event.target.value)} />
          </label>
          <label>
            Until
            <input type="time" value={end} onChange={(event) => setEnd(event.target.value)} />
          </label>
          <label>
            Peak ₹ / hour
            <input value={rate} onChange={(event) => setRate(event.target.value)} />
          </label>
          <button type="submit" disabled={busy || !label.trim() || !rate.trim()}>
            Save peak window
          </button>
        </form>
      ) : null}
    </div>
  )
}

function HappyHourRow({ item, canWrite, onSave }) {
  const [price, setPrice] = useState(item.happy_hour_price_rupees || "150.00")
  const [days, setDays] = useState(item.happy_hour_days || "1,2,3,4")
  const [start, setStart] = useState(item.happy_hour_start_local || "11:00")
  const [end, setEnd] = useState(item.happy_hour_end_local || "16:00")
  const [busy, setBusy] = useState(false)
  const active = Boolean(item.happy_hour_price_rupees)
  const unchanged =
    price === (item.happy_hour_price_rupees || "150.00") &&
    days === (item.happy_hour_days || "1,2,3,4") &&
    start === (item.happy_hour_start_local || "11:00") &&
    end === (item.happy_hour_end_local || "16:00")

  useEffect(() => {
    setPrice(item.happy_hour_price_rupees || "150.00")
    setDays(item.happy_hour_days || "1,2,3,4")
    setStart(item.happy_hour_start_local || "11:00")
    setEnd(item.happy_hour_end_local || "16:00")
  }, [item.id, item.happy_hour_price_rupees, item.happy_hour_days, item.happy_hour_start_local, item.happy_hour_end_local])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave({
        happy_hour_price_rupees: price,
        happy_hour_days: days,
        happy_hour_start_local: start,
        happy_hour_end_local: end,
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="peak-block">
      <p className="takings">
        {active
          ? `${item.code} happy hour ₹${item.happy_hour_price_rupees} · ${item.happy_hour_start_local}–${item.happy_hour_end_local} Asia/Kolkata`
          : `${item.code} has no happy hour. A recharge in the window uses this price.`}
      </p>
      {canWrite ? (
        <form className="stack peak-form" onSubmit={submit}>
          <div className="choices">
            {[
              ["1,2,3,4", "Mon–Thu"],
              ["1,2,3,4,5", "Weekdays"],
              ["1,2,3,4,5,6,7", "Every day"],
            ].map(([value, name]) => (
              <button key={value} type="button" className={days === value ? "selected" : ""} onClick={() => setDays(value)}>
                {name}
              </button>
            ))}
          </div>
          <label>
            From
            <input type="time" value={start} onChange={(event) => setStart(event.target.value)} />
          </label>
          <label>
            Until
            <input type="time" value={end} onChange={(event) => setEnd(event.target.value)} />
          </label>
          <label>
            Happy hour ₹
            <input value={price} onChange={(event) => setPrice(event.target.value)} />
          </label>
          <button type="submit" disabled={busy || unchanged}>
            Save happy hour
          </button>
          {active ? (
            <button
              className="secondary"
              type="button"
              disabled={busy}
              onClick={async () => {
                setBusy(true)
                try {
                  await onSave({ happy_hour_price_rupees: null })
                } finally {
                  setBusy(false)
                }
              }}
            >
              Remove
            </button>
          ) : null}
        </form>
      ) : null}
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

async function savePlayApp(path, body, token, onReload, onUnauthorized, onNotice, onError) {
  try {
    const saved = await api(path, { method: "PATCH", token, body })
    onNotice(saved.is_active ? `${saved.name} is on the play home.` : `${saved.name} is hidden from the play home.`)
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

function PcPairing({ token, stations, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const pcs = (stations || []).filter((station) => station.device_type === "PC")
  return (
    <div className="group">
      <h2>PC agents</h2>
      <p className="takings">Pair a diskless PC. That PC opens /play with the same MAC address and hardware id.</p>
      {pcs.map((station) => (
        <PairRow
          key={station.id}
          station={station}
          canWrite={canWrite}
          onSave={(body) => pairPc(station.code, body, token, onReload, onUnauthorized, onNotice, onError)}
        />
      ))}
    </div>
  )
}

function PairRow({ station, canWrite, onSave }) {
  const [mac, setMac] = useState(station.mac_address || "")
  const [hardware, setHardware] = useState(station.hardware_uuid || "")
  const [busy, setBusy] = useState(false)
  const paired = Boolean(station.mac_address)
  const unchanged = mac === (station.mac_address || "") && hardware === (station.hardware_uuid || "")

  useEffect(() => {
    setMac(station.mac_address || "")
    setHardware(station.hardware_uuid || "")
  }, [station.id, station.mac_address, station.hardware_uuid])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await onSave({ mac_address: mac, hardware_uuid: hardware })
    } finally {
      setBusy(false)
    }
  }

  const playPath =
    paired && station.mac_address && station.hardware_uuid
      ? `/play?mac=${encodeURIComponent(station.mac_address)}&hardware=${encodeURIComponent(station.hardware_uuid)}`
      : null

  return (
    <form className="pair-row" onSubmit={submit}>
      <strong>
        {station.code}
        {station.agent_desired === "UNPAIRED" ? " · no agent" : station.agent_desired ? ` · ${station.agent_desired.toLowerCase()}` : ""}
      </strong>
      <input value={mac} onChange={(event) => setMac(event.target.value)} placeholder="MAC" disabled={!canWrite || busy} />
      <input value={hardware} onChange={(event) => setHardware(event.target.value)} placeholder="Hardware id" disabled={!canWrite || busy} />
      {canWrite ? (
        <button type="submit" disabled={busy || !mac || !hardware || unchanged}>
          {paired ? "Save" : "Pair"}
        </button>
      ) : null}
      {playPath ? (
        <a className="takings" href={playPath}>
          Play
        </a>
      ) : null}
    </form>
  )
}

async function pairPc(code, body, token, onReload, onUnauthorized, onNotice, onError) {
  try {
    const saved = await api(`/stations/${code}/agent`, { method: "POST", token, body })
    onNotice(`${code} is paired. Open /play?mac=${saved.mac_address}&hardware=${saved.hardware_uuid} on that PC.`)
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

function VenueCard({ token, venue, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const [cafeName, setCafeName] = useState(venue?.cafe_name || "")
  const [timezone, setTimezone] = useState(venue?.timezone || "Asia/Kolkata")
  const [currency, setCurrency] = useState(venue?.currency_code || "INR")
  const [symbol, setSymbol] = useState(venue?.currency_symbol || "₹")
  const [methods, setMethods] = useState(venue?.payment_methods || ["CASH"])
  const [lanHost, setLanHost] = useState(venue?.lan_host || "")
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setCafeName(venue?.cafe_name || "")
    setTimezone(venue?.timezone || "Asia/Kolkata")
    setCurrency(venue?.currency_code || "INR")
    setSymbol(venue?.currency_symbol || "₹")
    setMethods(venue?.payment_methods || ["CASH"])
    setLanHost(venue?.lan_host || "")
  }, [venue])

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api("/venue", {
        method: "PATCH",
        token,
        body: {
          cafe_name: cafeName,
          timezone,
          currency_code: currency,
          currency_symbol: symbol,
          payment_methods: methods,
          lan_host: lanHost,
        },
      })
      onNotice("Venue settings saved.")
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

  function toggle(method) {
    setMethods((current) =>
      current.includes(method) ? current.filter((item) => item !== method) : [...current, method],
    )
  }

  return (
    <form className="panel" onSubmit={save}>
      <h2>Venue</h2>
      <label>
        Café name
        <input value={cafeName} onChange={(event) => setCafeName(event.target.value)} disabled={!canWrite} />
      </label>
      <div className="row">
        <label>
          Timezone
          <input value={timezone} onChange={(event) => setTimezone(event.target.value)} disabled={!canWrite} />
        </label>
        <label>
          Currency
          <input value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())} disabled={!canWrite} maxLength={3} />
        </label>
        <label>
          Symbol
          <input value={symbol} onChange={(event) => setSymbol(event.target.value)} disabled={!canWrite} />
        </label>
      </div>
      <label>
        Café LAN address
        <input
          value={lanHost}
          onChange={(event) => setLanHost(event.target.value)}
          disabled={!canWrite}
          placeholder="192.168.1.249"
        />
      </label>
      <p className="hint">Phones on café Wi-Fi use this address. localhost only works on the server itself.</p>
      <div className="method-row">
        {["CASH", "UPI", "CARD"].map((method) => (
          <label key={method} className="check">
            <input
              type="checkbox"
              checked={methods.includes(method)}
              onChange={() => toggle(method)}
              disabled={!canWrite}
            />
            {method}
          </label>
        ))}
      </div>
      {canWrite ? (
        <button type="submit" disabled={busy || !cafeName.trim() || methods.length === 0}>
          Save venue
        </button>
      ) : (
        <p className="hint">Owner can change venue settings.</p>
      )}
    </form>
  )
}

function StationSetup({ token, canWrite, onReload, onUnauthorized, onNotice, onError }) {
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const [zone, setZone] = useState("PC")
  const [busy, setBusy] = useState(false)

  if (!canWrite) {
    return null
  }

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api("/stations", {
        method: "POST",
        token,
        body: { code, display_name: name.trim() || code, device_type: zone },
      })
      onNotice(`${code.toUpperCase()} added.`)
      setCode("")
      setName("")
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
    <form className="panel" onSubmit={save}>
      <h2>Add station</h2>
      <div className="row">
        <label>
          Code
          <input value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder="PC-12" />
        </label>
        <label>
          Name
          <input value={name} onChange={(event) => setName(event.target.value)} placeholder="PC 12" />
        </label>
        <label>
          Zone
          <select value={zone} onChange={(event) => setZone(event.target.value)}>
            <option value="PC">PC</option>
            <option value="PS5">PS5</option>
            <option value="RACING_SIMULATOR">SIM</option>
            <option value="ADMIN_WORKSTATION">Cashier</option>
          </select>
        </label>
      </div>
      <button type="submit" disabled={busy || !code.trim()}>
        Add station
      </button>
    </form>
  )
}

function PosCatalog({ token, canWrite, venue, onUnauthorized, onNotice, onError }) {
  const [items, setItems] = useState([])
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const [category, setCategory] = useState("DRINK")
  const [price, setPrice] = useState("")
  const [busy, setBusy] = useState(false)
  const symbol = venue?.currency_symbol || "₹"

  async function reload() {
    try {
      setItems(await api("/pos/items", { token }))
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      onError(err.message)
    }
  }

  useEffect(() => {
    reload()
  }, [token])

  async function add(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api("/pos/items", {
        method: "POST",
        token,
        body: { code, name, category, price_rupees: price },
      })
      onNotice(`${code.toUpperCase()} added.`)
      setCode("")
      setName("")
      setPrice("")
      await reload()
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

  async function save(item, next) {
    try {
      await api(`/pos/items/${item.id}`, { method: "PATCH", token, body: next })
      onNotice(`${item.code} saved.`)
      await reload()
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      onError(err.message)
    }
  }

  return (
    <div className="group">
      <h2>Snacks and drinks</h2>
      <p className="takings">Desk sales can attach to an open session. They do not change the play bill.</p>
      {items.map((item) => (
        <PosItemRow key={item.id} item={item} symbol={symbol} canWrite={canWrite} onSave={save} />
      ))}
      {canWrite ? (
        <form className="stack" onSubmit={add}>
          <div className="row">
            <label>
              Code
              <input value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder="WATER" />
            </label>
            <label>
              Name
              <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Water" />
            </label>
            <label>
              Kind
              <select value={category} onChange={(event) => setCategory(event.target.value)}>
                <option value="DRINK">Drink</option>
                <option value="SNACK">Snack</option>
              </select>
            </label>
            <label>
              Price
              <input value={price} onChange={(event) => setPrice(event.target.value)} placeholder="20.00" />
            </label>
          </div>
          <button type="submit" disabled={busy || !code.trim() || !price.trim()}>
            Add item
          </button>
        </form>
      ) : (
        <p className="hint">Owner can change the snack list.</p>
      )}
    </div>
  )
}

function PosItemRow({ item, symbol, canWrite, onSave }) {
  const [price, setPrice] = useState(item.price_rupees)

  useEffect(() => {
    setPrice(item.price_rupees)
  }, [item.price_rupees])

  return (
    <div className="pos-row">
      <p>
        {item.name} · {item.category.toLowerCase()}
        {item.is_active ? "" : " · hidden"}
      </p>
      <label>
        {symbol}
        <input value={price} onChange={(event) => setPrice(event.target.value)} disabled={!canWrite} />
      </label>
      {canWrite ? (
        <>
          <button type="button" className="secondary" onClick={() => onSave(item, { price_rupees: price })}>
            Save
          </button>
          <button type="button" className="secondary" onClick={() => onSave(item, { is_active: !item.is_active })}>
            {item.is_active ? "Hide" : "Show"}
          </button>
        </>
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
