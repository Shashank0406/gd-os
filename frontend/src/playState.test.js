import assert from "node:assert/strict"
import test from "node:test"

import { pairFromLocation, stationScreen } from "./playState.js"

test("a locked station waits", () => {
  const screen = stationScreen({ view: { station_code: "PC-01", desired: "LOCK" }, unreachable: false })
  assert.equal(screen.waiting, true)
  assert.equal(screen.session, null)
  assert.equal(screen.station, "PC-01")
})

test("an unreachable server waits and does not keep the session on screen", () => {
  const screen = stationScreen({
    view: { station_code: "PC-01", desired: "UNLOCK", holder_name: "Guest" },
    unreachable: true,
  })
  assert.equal(screen.waiting, true)
  assert.equal(screen.session, null)
  assert.equal(screen.notice, "The café server is unreachable.")
  assert.equal(screen.station, "PC-01")
})

test("a paused station tells the player to wait for the cashier", () => {
  const screen = stationScreen({
    view: { station_code: "PC-01", desired: "LOCK", paused: true, holder_name: "Guest" },
    unreachable: false,
  })
  assert.equal(screen.paused, true)
  assert.equal(screen.waiting, false)
  assert.equal(screen.session.holder_name, "Guest")
})

test("a remotely locked station keeps the session on screen", () => {
  const screen = stationScreen({
    view: {
      station_code: "PC-01",
      desired: "LOCK",
      screen_locked: true,
      paused: false,
      holder_name: "Guest",
    },
    unreachable: false,
  })
  assert.equal(screen.locked, true)
  assert.equal(screen.waiting, false)
  assert.equal(screen.paused, false)
  assert.equal(screen.session.holder_name, "Guest")
})

test("a play link from the query is a kiosk pair", () => {
  const pair = pairFromLocation("?mac=aa:bb:cc:dd:ee:11&hardware=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
  assert.equal(pair.kiosk, true)
  assert.equal(pair.mac_address, "aa:bb:cc:dd:ee:11")
  assert.equal(pairFromLocation(""), null)
})
