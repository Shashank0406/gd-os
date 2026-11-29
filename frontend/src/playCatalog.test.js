import assert from "node:assert/strict"
import test from "node:test"

import { APPS, GAMES, headingFor, tilesFor } from "./playCatalog.js"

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
