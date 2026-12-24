import assert from "node:assert/strict"
import test from "node:test"

import { formatUse, hourLabel, reportCsv } from "./reports.js"

test("hour labels stay on the café clock", () => {
  assert.equal(hourLabel(9), "09:00")
  assert.equal(hourLabel(16), "16:00")
})

test("used time keeps hours and minutes", () => {
  assert.equal(formatUse(40), "0m 40s")
  assert.equal(formatUse(1800), "30m 00s")
  assert.equal(formatUse(5400), "1h 30m")
})

test("day report csv includes takings, hours, packs, and staff", () => {
  const csv = reportCsv(
    {
      date: "2026-12-24",
      timezone: "Asia/Kolkata",
      takings: { total_rupees: "150.00" },
      occupancy: { occupancy_percent: "1.2", occupied_seconds: 1800 },
      revenue_by_hour: [{ hour: 14, amount_rupees: "150.00", payment_count: 1 }],
      revenue_by_package: [{ name: "PC 1 hour", kind: "TIME", count: 1, amount_rupees: "150.00" }],
      staff_actions: { by_actor: [{ username: "desk", count: 2 }] },
    },
    "₹",
  )
  assert.match(csv, /150\.00/)
  assert.match(csv, /14:00,150\.00,1/)
  assert.match(csv, /PC 1 hour,TIME,1,150\.00/)
  assert.match(csv, /desk,2/)
})
