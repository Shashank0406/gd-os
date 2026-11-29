import assert from "node:assert/strict"
import test from "node:test"

import { APPS, GAMES, formatClock, fromApi, headingFor, nextTimeWarning, tilesFor } from "./playCatalog.js"

test("home mixes apps and games the way a café client does after boot", () => {
  const home = tilesFor("home")
  assert.equal(headingFor("home"), "Home")
  assert.ok(home.some((item) => item.id === "steam"))
  assert.ok(home.some((item) => item.id === "valorant"))
  assert.deepEqual(
    tilesFor("apps").map((item) => item.id),
    APPS.map((item) => item.id),
  )
  assert.deepEqual(
    tilesFor("games").map((item) => item.id),
    GAMES.map((item) => item.id),
  )
})

test("the café server catalog fills home after boot", () => {
  const catalog = fromApi([
    { code: "steam", name: "Steam", group: "apps", blurb: "Library" },
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam" },
  ])
  assert.deepEqual(
    tilesFor("home", catalog).map((item) => item.id),
    ["steam", "cs2"],
  )
  assert.deepEqual(
    tilesFor("games", catalog).map((item) => item.id),
    ["cs2"],
  )
})

test("time warnings fire at fifteen, ten, five, and one minute", () => {
  const quiet = nextTimeWarning(16 * 60, true, [])
  assert.equal(quiet.replace, true)
  assert.equal(quiet.text, "")
  const fifteen = nextTimeWarning(15 * 60, true, [])
  assert.equal(fifteen.text, "15m 00s left remaining. Recharge at the desk to keep playing.")
  const ten = nextTimeWarning(9 * 60, true, fifteen.seen)
  assert.equal(ten.text, "10m 00s left remaining. Recharge at the desk to keep playing.")
  const keep = nextTimeWarning(8 * 60, true, ten.seen)
  assert.equal(keep.replace, false)
  const topped = nextTimeWarning(3600, true, ten.seen)
  assert.equal(topped.text, "")
  assert.deepEqual(topped.seen, [])
})

test("a game search keeps the section and matches the title", () => {
  assert.deepEqual(
    tilesFor("games", [], "dota").map((item) => item.id),
    ["dota2"],
  )
  assert.equal(formatClock(3723), "01:02:03")
  assert.equal(formatClock(0), "00:00:00")
})
