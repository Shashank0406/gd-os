import { useEffect, useState } from "react"

import { api } from "./api.js"
import { GoogleSignIn, useAuthOptions } from "./customerAuth.jsx"
import { formatRemain } from "./playCatalog.js"
import "./play.css"

const TABS = [
  { id: "personal", label: "Personal Details" },
  { id: "time", label: "Time wallet" },
  { id: "orders", label: "Orders" },
  { id: "security", label: "Security" },
]

function when(value) {
  if (!value) {
    return "—"
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })
}

export function AccountBoard({ token, cafeName, remaining, onClose, onProfile }) {
  const [tab, setTab] = useState("personal")
  const [me, setMe] = useState(null)
  const [time, setTime] = useState(null)
  const [orders, setOrders] = useState([])
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  async function reload() {
    const [profile, wallet, history] = await Promise.all([
      api("/customers/me", { token }),
      api("/customers/me/time", { token }),
      api("/customers/me/orders", { token }),
    ])
    setMe(profile)
    setTime(wallet)
    setOrders(history)
    if (onProfile) {
      onProfile(profile)
    }
  }

  useEffect(() => {
    reload().catch((err) => setError(err.message))
  }, [token])

  return (
    <div className="gd-account">
      <header className="gd-account-top">
        <div>
          <p className="leap-kicker">{cafeName || "Gamers District"}</p>
          <h1>Account</h1>
        </div>
        {onClose ? (
          <button type="button" className="leap-choice" onClick={onClose}>
            Back
          </button>
        ) : null}
      </header>
      {me ? (
        <section className="gd-account-summary">
          <div>
            <small>Username</small>
            <strong>{me.username || "—"}</strong>
          </div>
          <div>
            <small>Member since</small>
            <strong>{when(me.created_at_utc)}</strong>
          </div>
          <div>
            <small>Cash balance</small>
            <strong>₹{me.wallet_balance_rupees}</strong>
          </div>
          <div>
            <small>{remaining == null ? "PC time left" : "Time to logout"}</small>
            <strong>{formatRemain(remaining ?? time?.remaining_seconds ?? me.pc_time_remaining_seconds)}</strong>
          </div>
        </section>
      ) : null}
      <nav className="gd-account-tabs">
        {TABS.map((item) => (
          <button key={item.id} type="button" className={tab === item.id ? "on" : ""} onClick={() => setTab(item.id)}>
            {item.label}
          </button>
        ))}
      </nav>
      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="takings">{notice}</p> : null}
      {tab === "personal" && me ? (
        <PersonalForm
          token={token}
          me={me}
          onSaved={async (profile) => {
            setMe(profile)
            setNotice("Personal details saved.")
            setError("")
            if (onProfile) {
              onProfile(profile)
            }
          }}
          onError={setError}
        />
      ) : null}
      {tab === "time" ? <TimeWallet time={time} /> : null}
      {tab === "orders" ? <Orders orders={orders} /> : null}
      {tab === "security" && me ? (
        <SecurityForm
          token={token}
          me={me}
          onSaved={(message) => {
            setNotice(message)
            setError("")
            reload().catch((err) => setError(err.message))
          }}
          onError={setError}
        />
      ) : null}
    </div>
  )
}

function PersonalForm({ token, me, onSaved, onError }) {
  const [displayName, setDisplayName] = useState(me.display_name || "")
  const [mobile, setMobile] = useState(me.mobile || "")
  const [email, setEmail] = useState(me.email || "")
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setDisplayName(me.display_name || "")
    setMobile(me.mobile || "")
    setEmail(me.email || "")
  }, [me])

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    onError("")
    try {
      const profile = await api("/customers/me", {
        method: "PATCH",
        token,
        body: { display_name: displayName, mobile, email },
      })
      onSaved(profile)
    } catch (err) {
      onError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function resend() {
    onError("")
    try {
      await api("/customers/me/verify-email/resend", { method: "POST", token })
      onSaved(me)
    } catch (err) {
      onError(err.message)
    }
  }

  return (
    <form className="gd-account-card" onSubmit={save}>
      <h2>Personal Details</h2>
      <label>
        Username
        <input value={me.username || ""} readOnly />
      </label>
      <label>
        Name
        <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" />
      </label>
      <label>
        Mobile
        <input value={mobile} onChange={(event) => setMobile(event.target.value)} inputMode="numeric" autoComplete="tel" />
      </label>
      <label>
        Email
        <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
      </label>
      <p>{me.email ? (me.email_verified ? "Email verified" : "Email not verified yet") : "No email on this account"}</p>
      {me.email && !me.email_verified ? (
        <button className="leap-choice" type="button" onClick={resend}>
          Resend verification email
        </button>
      ) : null}
      <button className="leap-go" type="submit" disabled={busy}>
        Save changes
      </button>
    </form>
  )
}

function TimeWallet({ time }) {
  const active = time?.active || []
  const past = time?.past || []
  return (
    <section className="gd-account-card">
      <h2>Time wallet</h2>
      <p>Ask the desk to add PC time. Active packs count toward time to logout.</p>
      <h3>Active</h3>
      {active.length ? (
        <ul className="gd-account-list">
          {active.map((lot) => (
            <li key={lot.id}>
              <strong>{lot.name}</strong>
              <span>{formatRemain(lot.seconds_remaining)} left</span>
              <span>Expires {when(lot.expires_at_utc)}</span>
              <span>
                ₹{lot.amount_rupees} · {lot.payment_method}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p>No active time packs.</p>
      )}
      <h3>Past</h3>
      {past.length ? (
        <ul className="gd-account-list">
          {past.map((lot) => (
            <li key={lot.id}>
              <strong>{lot.name}</strong>
              <span>{formatRemain(lot.seconds_remaining)} left</span>
              <span>Bought {when(lot.sold_at_utc)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p>Consumed or expired packs will show here.</p>
      )}
    </section>
  )
}

function Orders({ orders }) {
  return (
    <section className="gd-account-card">
      <h2>Orders</h2>
      {orders.length ? (
        <ul className="gd-account-list">
          {orders.map((row) => (
            <li key={`${row.kind}-${row.id}`}>
              <strong>{row.title}</strong>
              <span>
                ₹{row.amount_rupees} · {row.payment_method}
              </span>
              <span>{when(row.recorded_at_utc)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p>Once you buy time, snacks, or wallet credit, it will be displayed here.</p>
      )}
    </section>
  )
}

function SecurityForm({ token, me, onSaved, onError }) {
  const options = useAuthOptions()
  const [currentPassword, setCurrentPassword] = useState("")
  const [newPassword, setNewPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [busy, setBusy] = useState(false)

  async function linkGoogle(idToken) {
    onError("")
    try {
      await api("/customers/me/google", { method: "POST", token, body: { id_token: idToken } })
      onSaved("Google sign-in linked.")
    } catch (err) {
      onError(err.message)
    }
  }

  async function save(event) {
    event.preventDefault()
    if (newPassword !== confirm) {
      onError("Passwords don't match.")
      return
    }
    setBusy(true)
    onError("")
    try {
      await api("/customers/me/password", {
        method: "POST",
        token,
        body: { current_password: currentPassword || null, new_password: newPassword },
      })
      setCurrentPassword("")
      setNewPassword("")
      setConfirm("")
      onSaved("Password saved.")
    } catch (err) {
      onError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="gd-account-card" onSubmit={save}>
      <h2>Security</h2>
      <p>{me.has_password ? "Change the password for this GD account." : "Set a password so this account can sign in without Google."}</p>
      {me.has_password ? (
        <label>
          Current password
          <input type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} autoComplete="current-password" />
        </label>
      ) : null}
      <label>
        New password
        <input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} autoComplete="new-password" />
      </label>
      <label>
        Confirm password
        <input type="password" value={confirm} onChange={(event) => setConfirm(event.target.value)} autoComplete="new-password" />
      </label>
      <button className="leap-go" type="submit" disabled={busy || newPassword.length < 8}>
        Save password
      </button>
      <h3>Google</h3>
      <p>{me.has_google ? "Google sign-in is linked to this account." : "Link Google so this account can sign in without typing the password."}</p>
      {!me.has_google && options.google ? (
        <GoogleSignIn
          clientId={options.google_client_id}
          onCredential={linkGoogle}
          onError={onError}
          caption="Link Google"
          label="Link Google"
        />
      ) : null}
    </form>
  )
}

export function AccountPage() {
  const [cafeName, setCafeName] = useState("Gamers District")
  const token = sessionStorage.getItem("gd-os-play-token") || sessionStorage.getItem("gd-os-book-token") || ""

  useEffect(() => {
    api("/venue")
      .then((venue) => {
        const name = venue.cafe_name || "Gamers District"
        setCafeName(name)
        document.title = `${name} · Account`
      })
      .catch(() => {
        document.title = "Account"
      })
  }, [])

  if (!token) {
    return (
      <main className="gd-account-page">
        <section className="gd-account-card">
          <h1>Account</h1>
          <p>Sign in on this PC or the booking page, then open Account.</p>
          <p>
            <a href="/play">Play</a> · <a href="/book">Book</a>
          </p>
        </section>
      </main>
    )
  }

  return (
    <main className="gd-account-page">
      <AccountBoard token={token} cafeName={cafeName} />
    </main>
  )
}
