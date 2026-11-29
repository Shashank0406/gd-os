import assert from "node:assert/strict"
import test from "node:test"

import { endButtonLabel, floorOccupancy, overtimeCue, playClockLine, playOvertimeChime, runningDue, tileLabel, tileMatches, tileShown, tileStripe, uniqueMatch } from "./floorTile.js"

const start = "2026-11-29T11:00:00.000Z"
const now = Date.parse("2026-11-29T11:05:00.000Z")

test("a free PC stays a status line", () => {
  const label = tileLabel({ code: "PC-02", status: "AVAILABLE", is_billable: true, agent_desired: "UNPAIRED" }, [])
  assert.equal(label, "AVAILABLE · No agent")
})

test("a postpaid tile shows the guest and elapsed time", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "UNLOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Tile name",
        purchased_seconds: 0,
        started_at_utc: start,
        billing_mode: "POSTPAID",
        hourly_rate_rupees: "150.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "2.50",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Unlock · Tile name · 5m 00s · ₹12.50")
})

test("a paused tile freezes elapsed time", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "LOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Pause check",
        purchased_seconds: 0,
        started_at_utc: start,
        billing_mode: "POSTPAID",
        hourly_rate_rupees: "150.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "2.50",
        paused: true,
        pause_seconds: 0,
        paused_at_utc: "2026-11-29T11:02:00.000Z",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Pause check · Paused · 2m 00s · ₹5.00")
})

test("a locked tile keeps elapsed time and says locked", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "LOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Lock check",
        purchased_seconds: 0,
        started_at_utc: start,
        billing_mode: "POSTPAID",
        hourly_rate_rupees: "150.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "2.50",
        paused: false,
        screen_locked: true,
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Lock check · Locked · 5m 00s · ₹12.50")
})

test("a prepaid tile shows overtime after the purchased time", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const label = tileLabel(
    { code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null },
    [
      {
        station_code: "PS5-01",
        holder_name: "Ravi",
        purchased_seconds: 3600,
        started_at_utc: start,
        billing_mode: "PREPAID",
        hourly_rate_rupees: "250.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        package_price_rupees: "250.00",
        amount_paid_rupees: "250.00",
        balance_rupees: "12.50",
      },
    ],
    later,
  )
  assert.equal(label, "IN SESSION · Ravi · Overtime · ₹20.83")
})

test("a prepaid tile shows time left", () => {
  const label = tileLabel(
    { code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null },
    [
      {
        station_code: "PS5-01",
        holder_name: "Ravi",
        purchased_seconds: 3600,
        started_at_utc: start,
        billing_mode: "PREPAID",
        hourly_rate_rupees: "250.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        package_price_rupees: "250.00",
        amount_paid_rupees: "250.00",
        balance_rupees: "0.00",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Ravi · 55m 00s left · ₹0.00")
})

test("a postpaid tile steps the due when the next minute starts", () => {
  const justUnder = Date.parse("2026-11-29T11:00:59.000Z")
  const justOver = Date.parse("2026-11-29T11:01:01.000Z")
  const play = {
    station_code: "PC-15",
    holder_name: "Tick due",
    purchased_seconds: 0,
    started_at_utc: start,
    billing_mode: "POSTPAID",
    hourly_rate_rupees: "150.00",
    billing_increment_seconds: 60,
    minimum_duration_seconds: 60,
    amount_paid_rupees: "0.00",
    balance_rupees: "2.50",
  }
  const station = { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "UNLOCK" }
  assert.equal(tileLabel(station, [play], justUnder), "IN SESSION · Unlock · Tick due · 0m 59s · ₹2.50")
  assert.equal(tileLabel(station, [play], justOver), "IN SESSION · Unlock · Tick due · 1m 01s · ₹5.00")
  assert.equal(endButtonLabel(play, justUnder), "End and take ₹2.50")
  assert.equal(endButtonLabel(play, justOver), "End and take ₹5.00")
  assert.equal(playClockLine(play, justUnder), "Pay at the end")
  assert.equal(runningDue(play, justUnder), "2.50")
  assert.equal(runningDue(play, justOver), "5.00")
})

test("play shows overtime after purchased time on the local clock", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const prepaid = {
    purchased_seconds: 3600,
    started_at_utc: start,
    billing_mode: "PREPAID",
    hourly_rate_rupees: "250.00",
    billing_increment_seconds: 60,
    package_price_rupees: "250.00",
    amount_paid_rupees: "250.00",
  }
  assert.equal(playClockLine(prepaid, now), "Time left 55m 00s")
  assert.equal(playClockLine(prepaid, later), "Overtime")
  assert.equal(runningDue(prepaid, now), "0.00")
  assert.equal(runningDue(prepaid, later), "20.83")
})

test("the floor finder matches a station code or a player name", () => {
  const pc15 = { code: "PC-15", status: "IN_SESSION", is_billable: true }
  const pc02 = { code: "PC-02", status: "AVAILABLE", is_billable: true }
  const sessions = [{ station_code: "PC-15", holder_name: "Ravi" }]
  assert.equal(tileMatches(pc15, sessions, ""), true)
  assert.equal(tileMatches(pc02, sessions, "  "), true)
  assert.equal(tileMatches(pc15, sessions, "pc-15"), true)
  assert.equal(tileMatches(pc15, sessions, "RAV"), true)
  assert.equal(tileMatches(pc02, sessions, "ravi"), false)
  assert.equal(tileMatches(pc02, sessions, "pc-15"), false)
  const desk = { code: "CASHIER-01", status: "AVAILABLE", is_billable: false }
  assert.equal(uniqueMatch([pc15, pc02, desk], sessions, ""), null)
  assert.equal(uniqueMatch([pc15, pc02, desk], sessions, "pc"), null)
  assert.equal(uniqueMatch([pc15, pc02, desk], sessions, "pc-15"), "PC-15")
  assert.equal(uniqueMatch([pc15, pc02, desk], sessions, "ravi"), "PC-15")
})

test("the floor can show occupancy and filter by play", () => {
  const pc15 = { code: "PC-15", status: "IN_SESSION", is_billable: true }
  const pc02 = { code: "PC-02", status: "AVAILABLE", is_billable: true }
  const desk = { code: "CASHIER-01", status: "AVAILABLE", is_billable: false }
  const paused = {
    station_code: "PC-15",
    holder_name: "Ravi",
    purchased_seconds: 0,
    paused: true,
    started_at_utc: start,
  }
  const occupancy = floorOccupancy([pc15, pc02, desk])
  assert.equal(occupancy.busy, 1)
  assert.equal(occupancy.total, 2)
  assert.equal(tileShown(pc15, [paused], "all"), true)
  assert.equal(tileShown(desk, [paused], "all"), true)
  assert.equal(tileShown(pc15, [paused], "busy"), true)
  assert.equal(tileShown(pc02, [paused], "busy"), false)
  assert.equal(tileShown(desk, [paused], "busy"), false)
  assert.equal(tileShown(pc02, [paused], "free"), true)
  assert.equal(tileShown(pc15, [paused], "free"), false)
  assert.equal(tileShown(pc15, [paused], "attention"), true)
  assert.equal(tileShown(pc02, [paused], "attention"), false)
})

test("a paused tile uses the pause stripe instead of overtime", () => {
  const pc15 = { code: "PC-15", status: "IN_SESSION", is_billable: true }
  const ps5 = { code: "PS5-01", status: "IN_SESSION", is_billable: true }
  const free = { code: "PC-02", status: "AVAILABLE", is_billable: true }
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const paused = {
    station_code: "PC-15",
    purchased_seconds: 3600,
    paused: true,
    started_at_utc: start,
  }
  const overtime = {
    station_code: "PS5-01",
    purchased_seconds: 3600,
    paused: false,
    started_at_utc: start,
  }
  assert.equal(tileStripe(pc15, [paused], later), "paused")
  assert.equal(tileStripe(ps5, [overtime], later), "overtime")
  assert.equal(tileStripe(free, [], later), "")
})

test("overtime sounds once when prepaid time runs out", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const play = {
    id: "sess-1",
    station_code: "PS5-01",
    purchased_seconds: 3600,
    paused: false,
    started_at_utc: start,
  }
  const first = overtimeCue([play], later, null)
  assert.deepEqual(first.alerts, [])
  assert.deepEqual(first.seen, ["sess-1"])
  const again = overtimeCue([play], later, first.seen)
  assert.deepEqual(again.alerts, [])
  const crossing = overtimeCue([play], later, [])
  assert.deepEqual(crossing.alerts, ["sess-1"])
  const paused = overtimeCue([{ ...play, paused: true }], later, [])
  assert.deepEqual(paused.alerts, [])
  const silent = playOvertimeChime({})
  assert.equal(silent, false)
})
