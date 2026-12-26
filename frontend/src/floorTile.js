import { sessionChargeRupees, unpaidRupees } from "./money.js"

export function formatPlayClock(seconds) {
  const total = Math.max(0, seconds || 0)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }
  return `${minutes}m ${String(rest).padStart(2, "0")}s`
}

export function stationLabel(station) {
  const status = station.is_billable ? station.status.replaceAll("_", " ") : "Not billed"
  if (station.agent_desired === "UNPAIRED") {
    return `${status} · No agent`
  }
  if (station.agent_desired === "LOCK") {
    return `${status} · Lock`
  }
  if (station.agent_desired === "UNLOCK") {
    return `${status} · Unlock`
  }
  return status
}

export function tileLabel(station, sessions, nowMs = Date.now()) {
  const play = sessions.find((item) => item.station_code === station.code)
  const base = stationLabel(station)
  if (!play) {
    return base
  }
  const parts = [base]
  if (play.holder_name) {
    parts.push(play.holder_name)
  }
  const elapsed = playedSeconds(play, nowMs)
  if (play.paused) {
    parts.push("Paused")
  }
  if (play.screen_locked || play.player_locked) {
    parts.push("Locked")
  }
  if (!play.player_logged_in && play.billing_mode === "ACCOUNT_TIME") {
    parts.push("Waiting for login")
  } else if (play.clock_started && remainingSeconds(play, nowMs) <= 0) {
    parts.push("Time up")
  } else if (!play.clock_started && play.billing_mode === "ACCOUNT_TIME") {
    parts.push("Recharge")
  } else if (play.purchased_seconds > 0 || play.remaining_seconds != null) {
    const left = remainingSeconds(play, nowMs)
    parts.push(left <= 0 ? "Time up" : `${formatPlayClock(left)} left`)
  } else {
    parts.push(formatPlayClock(elapsed))
  }
  const due = runningDue(play, nowMs)
  if (due != null && due !== "" && Number(due) > 0) {
    parts.push(`₹${due}`)
  }
  return parts.join(" · ")
}

export function remainingSeconds(play, nowMs = Date.now()) {
  if (play.remaining_seconds != null && !play.clock_started) {
    return play.remaining_seconds
  }
  if (play.purchased_seconds > 0) {
    return play.purchased_seconds - playedSeconds(play, nowMs)
  }
  if (play.remaining_seconds != null) {
    return play.remaining_seconds
  }
  return 0
}

export function runningDue(play, nowMs = Date.now()) {
  if (play.billing_mode === "ACCOUNT_TIME" || play.billing_mode === "FREE_PLAY") {
    return "0.00"
  }
  if (play.billing_increment_seconds && play.hourly_rate_rupees) {
    return unpaidRupees(sessionChargeRupees(play, playedSeconds(play, nowMs)), play.amount_paid_rupees)
  }
  return play.balance_rupees || ""
}

export function runningCharge(play, nowMs = Date.now()) {
  if (play.billing_increment_seconds && play.hourly_rate_rupees) {
    return sessionChargeRupees(play, playedSeconds(play, nowMs))
  }
  return play.balance_rupees || ""
}

export function endButtonLabel(play, nowMs = Date.now()) {
  const balance = runningDue(play, nowMs)
  return Number(balance) > 0 ? `End and take ₹${balance}` : "End session"
}

export function floorOccupancy(stations) {
  const billable = stations.filter((station) => station.is_billable)
  return {
    busy: billable.filter((station) => station.status === "IN_SESSION").length,
    total: billable.length,
  }
}

export function tileShown(station, sessions, filter, nowMs = Date.now()) {
  if (!filter || filter === "all") {
    return true
  }
  if (!station.is_billable) {
    return false
  }
  if (filter === "busy") {
    return station.status === "IN_SESSION"
  }
  if (filter === "free") {
    return station.status === "AVAILABLE"
  }
  if (filter === "attention") {
    const play = sessions.find((item) => item.station_code === station.code)
    return Boolean(play && (play.paused || play.screen_locked || play.player_locked || isOvertime(play, nowMs)))
  }
  return true
}

export function tileMatches(station, sessions, query) {
  const needle = (query || "").trim().toLowerCase()
  if (!needle) {
    return true
  }
  if (station.code.toLowerCase().includes(needle)) {
    return true
  }
  const play = sessions.find((item) => item.station_code === station.code)
  return Boolean(play?.holder_name && play.holder_name.toLowerCase().includes(needle))
}

export function uniqueMatch(stations, sessions, query) {
  if (!(query || "").trim()) {
    return null
  }
  const hits = stations.filter((station) => station.is_billable && tileMatches(station, sessions, query))
  return hits.length === 1 ? hits[0].code : null
}

export function tileStripe(station, sessions, nowMs = Date.now()) {
  const play = sessions.find((item) => item.station_code === station.code)
  if (!play) {
    return ""
  }
  if (play.paused) {
    return "paused"
  }
  if (isOvertime(play, nowMs)) {
    return "overtime"
  }
  return ""
}

export function isOvertime(play, nowMs = Date.now()) {
  return Boolean(play && play.clock_started && remainingSeconds(play, nowMs) <= 0)
}

export function overtimeCue(sessions, nowMs, seenIds) {
  const current = sessions
    .filter((play) => play.id && !play.paused && isOvertime(play, nowMs))
    .map((play) => play.id)
  if (seenIds == null) {
    return { alerts: [], seen: current }
  }
  const known = new Set(seenIds)
  return { alerts: current.filter((id) => !known.has(id)), seen: current }
}

export function playOvertimeChime(audioWindow = globalThis) {
  const Ctx = audioWindow.AudioContext || audioWindow.webkitAudioContext
  if (!Ctx) {
    return false
  }
  const ctx = new Ctx()
  const startAt = ctx.currentTime
  const beep = (at, freq) => {
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = "sine"
    osc.frequency.value = freq
    gain.gain.setValueAtTime(0.0001, at)
    gain.gain.exponentialRampToValueAtTime(0.12, at + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.16)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start(at)
    osc.stop(at + 0.18)
  }
  beep(startAt, 880)
  beep(startAt + 0.22, 1174)
  if (typeof ctx.close === "function") {
    audioWindow.setTimeout(() => ctx.close(), 500)
  }
  return true
}

export function playedSeconds(play, nowMs) {
  if (play.clock_started === false) {
    return 0
  }
  const started = Date.parse(play.started_at_utc)
  if (!Number.isFinite(started)) {
    return 0
  }
  const wall = Math.max(0, Math.floor((nowMs - started) / 1000))
  let paused = play.pause_seconds || 0
  if (play.paused_at_utc) {
    paused += Math.max(0, Math.floor((nowMs - Date.parse(play.paused_at_utc)) / 1000))
  }
  return Math.max(0, wall - paused)
}

export function playClockLine(session, nowMs = Date.now()) {
  if (!session.clock_started) {
    return session.player_logged_in ? "Recharge at the desk" : "Waiting for login"
  }
  const left = remainingSeconds(session, nowMs)
  return left <= 0 ? "Time up" : `Time left ${formatPlayClock(left)}`
}
