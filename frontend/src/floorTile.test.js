import assert from "node:assert/strict"
import test from "node:test"

import { tileLabel } from "./floorTile.js"

const start = "2026-11-29T11:00:00.000Z"
const now = Date.parse("2026-11-29T11:05:00.000Z")

test("a free PC stays a status line", () => {
  const label = tileLabel({ code: "PC-02", status: "AVAILABLE", is_billable: true, agent_desired: "UNPAIRED" }, [])
  assert.equal(label, "AVAILABLE · No agent")
})

test("a postpaid tile shows the guest and elapsed time", () => {
  const label = tileLabel(
    { code: "PC-15", status: "IN_SESSION", is_billable: true, agent_desired: "UNLOCK" },
    [{ station_code: "PC-15", holder_name: "Tile name", purchased_seconds: 0, started_at_utc: start, balance_rupees: "2.50" }],
    now,
  )
  assert.equal(label, "IN SESSION · Unlock · Tile name · 5m 00s · ₹2.50")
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
        balance_rupees: "2.50",
        paused: true,
        pause_seconds: 0,
        paused_at_utc: "2026-11-29T11:02:00.000Z",
      },
    ],
    now,
  )
  assert.equal(label, "IN SESSION · Lock · Pause check · Paused · 2m 00s · ₹2.50")
})

test("a prepaid tile shows overtime after the purchased time", () => {
  const later = Date.parse("2026-11-29T12:05:00.000Z")
  const label = tileLabel(
    { code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null },
    [{ station_code: "PS5-01", holder_name: "Ravi", purchased_seconds: 3600, started_at_utc: start, balance_rupees: "12.50" }],
    later,
  )
  assert.equal(label, "IN SESSION · Ravi · Overtime · ₹12.50")
})

test("a prepaid tile shows time left", () => {
  const label = tileLabel(
    { code: "PS5-01", status: "IN_SESSION", is_billable: true, agent_desired: null },
    [{ station_code: "PS5-01", holder_name: "Ravi", purchased_seconds: 3600, started_at_utc: start, balance_rupees: "0.00" }],
    now,
  )
  assert.equal(label, "IN SESSION · Ravi · 55m 00s left · ₹0.00")
})
