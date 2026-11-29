import assert from "node:assert/strict"
import test from "node:test"

import { chargeRupees, memberHourly, prepaidDue, sessionChargeRupees, unpaidRupees } from "./money.js"

test("a full hour stays the hourly rate", () => {
  assert.equal(chargeRupees("150.00", 3600), "150.00")
  assert.equal(chargeRupees("250.00", 3600), "250.00")
  assert.equal(chargeRupees("800.00", 3600), "800.00")
})

test("one minute rounds half up", () => {
  assert.equal(chargeRupees("150.00", 60), "2.50")
  assert.equal(chargeRupees("250.00", 60), "4.17")
  assert.equal(chargeRupees("800.00", 60), "13.33")
  assert.equal(chargeRupees("120.00", 60), "2.00")
  assert.equal(chargeRupees("200.00", 60), "3.33")
  assert.equal(chargeRupees("640.00", 60), "10.67")
})

test("member hourly follows the station kind", () => {
  const member = {
    membership_pc_hourly_rate_rupees: "120.00",
    membership_ps5_hourly_rate_rupees: "200.00",
    membership_sim_hourly_rate_rupees: "640.00",
  }
  assert.equal(memberHourly(member, "PC"), "120.00")
  assert.equal(memberHourly(member, "PS5"), "200.00")
  assert.equal(memberHourly(member, "RACING_SIMULATOR"), "640.00")
  assert.equal(memberHourly(member, "ADMIN_WORKSTATION"), "")
})

test("ninety minutes of simulator time is 1200 rupees", () => {
  assert.equal(chargeRupees("800.00", 5400), "1200.00")
})

test("prepaid preview uses the billing increment and minimum", () => {
  assert.equal(prepaidDue("150.00", 3600, 60, 60), "150.00")
  assert.equal(prepaidDue("150.00", 30, 60, 60), "2.50")
})

test("session charge is zero for account time and keeps the package price", () => {
  const bank = {
    billing_mode: "ACCOUNT_TIME",
    hourly_rate_rupees: "200.00",
    billing_increment_seconds: 60,
    minimum_duration_seconds: 60,
  }
  assert.equal(sessionChargeRupees(bank, 59), "0.00")
  assert.equal(sessionChargeRupees(bank, 3600), "0.00")
  const prepaid = {
    billing_mode: "PREPAID",
    hourly_rate_rupees: "200.00",
    billing_increment_seconds: 60,
    purchased_seconds: 3600,
    package_price_rupees: "200.00",
  }
  assert.equal(sessionChargeRupees(prepaid, 3300), "200.00")
  assert.equal(sessionChargeRupees(prepaid, 3900), "200.00")
  assert.equal(unpaidRupees("200.00", "200.00"), "0.00")
})
