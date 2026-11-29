import assert from "node:assert/strict"
import test from "node:test"

import { APPS, GAMES, fromApi, headingFor, tilesFor } from "./playCatalog.js"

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
