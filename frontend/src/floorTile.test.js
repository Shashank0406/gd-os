import assert from "node:assert/strict"
import test from "node:test"

import { endButtonLabel, floorOccupancy, overtimeCue, playClockLine, playOvertimeChime, runningDue, tileLabel, tileMatches, tileShown, tileStripe, uniqueMatch } from "./floorTile.js"

const start = "2026-11-29T11:00:00.000Z"
const now = Date.parse("2026-11-29T11:05:00.000Z")

test("a free PC stays a status line", () => {
  const label = tileLabel({ code: "PC-02", status: "AVAILABLE", is_billable: true, agent_desired: "UNPAIRED" }, [])
  assert.equal(label, "AVAILABLE · No agent")
})

test("an assigned PC waits for login", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "LOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Tile name",
        purchased_seconds: 0,
        started_at_utc: start,
        billing_mode: "ACCOUNT_TIME",
        player_logged_in: false,
        clock_started: false,
        remaining_seconds: 0,
        hourly_rate_rupees: "200.00",
        billing_increment_seconds: 60,
        minimum_duration_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "0.00",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Tile name · Waiting for login")
})

test("a logged-in PC with no time says recharge", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "LOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Need time",
        purchased_seconds: 0,
        started_at_utc: start,
        billing_mode: "ACCOUNT_TIME",
        player_logged_in: true,
        clock_started: false,
        remaining_seconds: 0,
        hourly_rate_rupees: "200.00",
        billing_increment_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "0.00",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Need time · Recharge")
})

test("a locked tile keeps time left and says locked", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "LOCK" },
    [
      {
        station_code: "PC-15",
        holder_name: "Lock check",
        purchased_seconds: 3600,
        started_at_utc: start,
        billing_mode: "ACCOUNT_TIME",
        clock_started: true,
        player_logged_in: true,
        remaining_seconds: 3300,
        hourly_rate_rupees: "200.00",
        billing_increment_seconds: 60,
        amount_paid_rupees: "0.00",
        balance_rupees: "0.00",
        paused: false,
        screen_locked: true,
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Lock check · Locked · 55m 00s left")
})

test("a prepaid tile shows time left without overtime rupees", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const play = {
    station_code: "PS5-01",
    holder_name: "Ravi",
    purchased_seconds: 3600,
    started_at_utc: start,
    billing_mode: "PREPAID",
    clock_started: true,
    hourly_rate_rupees: "200.00",
    billing_increment_seconds: 60,
    minimum_duration_seconds: 60,
    package_price_rupees: "200.00",
    amount_paid_rupees: "200.00",
    balance_rupees: "0.00",
  }
  assert.equal(
    tileLabel({ code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null }, [play], now),
    "IN SESSION · Ravi · 55m 00s left",
  )
  assert.equal(
    tileLabel({ code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null }, [play], later),
    "IN SESSION · Ravi · Time up",
  )
})

test("account time due stays zero", () => {
  const play = {
    station_code: "PC-15",
    holder_name: "Tick due",
    purchased_seconds: 3600,
    started_at_utc: start,
    billing_mode: "ACCOUNT_TIME",
    clock_started: true,
    player_logged_in: true,
    hourly_rate_rupees: "200.00",
    billing_increment_seconds: 60,
    minimum_duration_seconds: 60,
    amount_paid_rupees: "0.00",
    balance_rupees: "0.00",
  }
  const station = { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "UNLOCK" }
  assert.equal(tileLabel(station, [play], now), "IN SESSION · Unlock · Tick due · 55m 00s left")
  assert.equal(endButtonLabel(play, now), "End session")
  assert.equal(playClockLine(play, now), "Time left 55m 00s")
  assert.equal(runningDue(play, now), "0.00")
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
    clock_started: true,
    started_at_utc: start,
  }
  const overtime = {
    station_code: "PS5-01",
    purchased_seconds: 3600,
    paused: false,
    clock_started: true,
    started_at_utc: start,
  }
  assert.equal(tileStripe(pc15, [paused], later), "paused")
  assert.equal(tileStripe(ps5, [overtime], later), "overtime")
  assert.equal(tileStripe(free, [], later), "")
})

test("time-up sounds once when remaining hits zero", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const play = {
    id: "sess-1",
    station_code: "PS5-01",
    purchased_seconds: 3600,
    paused: false,
    clock_started: true,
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
