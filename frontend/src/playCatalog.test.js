import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"

import { APPS, GAMES, continueTile, coverArt, filterKeys, formatClock, fromApi, headingFor, hudLines, launcherKey, nextTimeWarning, recentTiles, remainingNow, savePath, tileNote, tilesFor } from "./playCatalog.js"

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

test("the play view keeps wallet and membership apart from PC time", () => {
  const lines = hudLines({
    paused: true,
    screen_locked: true,
    player_message: "Come to the desk.",
    just_play_message: "Ask the desk. A venue account is reserved for this PC.",
    wallet_balance_rupees: "50.00",
    membership_name: "Monthly",
    save_status: "saved",
    remaining_seconds: 600,
  })
  assert.ok(lines.includes("Wallet ₹50.00"))
  assert.ok(lines.includes("Membership Monthly"))
  assert.ok(lines.includes("Paused"))
  assert.equal(lines.includes("600"), false)
})

test("a missing executable is not installed and Just Play is labeled", () => {
  const catalog = fromApi([
    { code: "obs", name: "OBS", group: "apps", blurb: "Stream", installed: false, account_mode: "own" },
    { code: "steam", name: "Steam", group: "apps", blurb: "Library", account_mode: "just_play", genre: "Launcher" },
  ])
  assert.equal(tileNote(catalog[0]), "Not installed")
  assert.equal(tileNote(catalog[1]), "Just Play")
  assert.equal(catalog[1].genre, "Launcher")
})

test("recent tiles follow the account order and skip unknown codes", () => {
  const catalog = fromApi([
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam" },
    { code: "dota2", name: "Dota 2", group: "games", blurb: "Steam" },
  ])
  assert.deepEqual(
    recentTiles(catalog, ["dota2", "missing", "cs2"]).map((item) => item.id),
    ["dota2", "cs2"],
  )
})

test("the home button continues the last launch and skips a missing one", () => {
  const games = fromApi([
    { code: "valorant", name: "Valorant", group: "games", blurb: "Riot" },
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam" },
  ])
  const recent = fromApi([
    { code: "obs", name: "OBS", group: "apps", blurb: "Stream", installed: false },
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam" },
  ])
  assert.equal(continueTile(games, recent).id, "cs2")
  assert.equal(continueTile(games, []).id, "valorant")
})

test("the home button stays on a game when the library was opened last", () => {
  const games = fromApi([
    { code: "valorant", name: "Valorant", group: "games", blurb: "Riot", launch_uri: "riotclient://" },
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam", launch_uri: "steam://rungameid/730" },
    { code: "games", name: "All games", group: "games", blurb: "Steam library", launch_uri: "steam://open/games" },
  ])
  const recent = [
    games.find((item) => item.id === "games"),
    { id: "steam", name: "Steam", group: "apps", blurb: "Library", launchUri: "steam://open/games" },
    games.find((item) => item.id === "cs2"),
  ]
  assert.equal(continueTile(games, recent).id, "cs2")
  assert.equal(continueTile(games, [recent[0]]).id, "valorant")
})

test("a cloud save stays inside the game folder", () => {
  assert.equal(savePath("saves", "slot.txt"), "saves/slot.txt")
  assert.equal(savePath("saves", "../slot.txt"), "saves/slot.txt")
  assert.equal(savePath("", "slot.txt"), "")
  const catalog = fromApi([{ code: "cs2", name: "CS2", group: "games", blurb: "Steam", save_allowlist: "saves;config" }])
  assert.deepEqual(catalog[0].saveFolders, ["saves", "config"])
})

test("game covers and launcher filters follow the café catalog", () => {
  const catalog = fromApi([
    { code: "valorant", name: "Valorant", group: "games", blurb: "Riot", launch_uri: "riotclient://" },
    { code: "cs2", name: "CS2", group: "games", blurb: "Steam", launch_uri: "steam://rungameid/730" },
    { code: "steam", name: "Steam", group: "apps", blurb: "Library", launch_uri: "steam://open/games" },
    { code: "discord", name: "Discord", group: "apps", blurb: "Chat", launch_uri: "discord://" },
    { code: "riot", name: "Riot", group: "apps", blurb: "Riot Client", launch_uri: "riotclient://" },
    { code: "epic", name: "Epic", group: "apps", blurb: "Epic Games", launch_uri: "com.epicgames.launcher://" },
  ])
  assert.equal(coverArt(catalog[0]).mark, "VAL")
  assert.equal(coverArt(catalog[1]).image, "/covers/cs2.jpg")
  assert.equal(coverArt(catalog[1]).hero, "/covers/cs2-hero.jpg")
  assert.equal(coverArt(catalog[2]).image, "/covers/steam.jpg")
  assert.equal(coverArt(catalog[3]).image, "/covers/discord.jpg")
  assert.equal(coverArt(catalog[4]).image, "/covers/riot.jpg")
  assert.equal(coverArt(catalog[5]).image, "/covers/epic.jpg")
  assert.equal(coverArt({ id: "games", name: "All games" }).image, "/covers/games.jpg")
  assert.equal(coverArt(catalog[0]).video, "/videos/valorant.mp4")
  assert.equal(coverArt(catalog[1]).video, "/videos/cs2.mp4")
  assert.equal(launcherKey(catalog[1]), "Steam")
  assert.deepEqual(filterKeys(catalog), ["Riot", "Steam", "Discord", "Epic"])
  assert.equal(remainingNow({ remaining_seconds: 120, clock_started: true, paused: false }, 1000, 4000), 117)
  assert.equal(remainingNow({ remaining_seconds: 120, clock_started: true, paused: true }, 1000, 4000), 120)
})

test("play home receives the cafe name after login", () => {
  const source = readFileSync(new URL("./Play.jsx", import.meta.url), "utf8")
  assert.match(source, /function HomeBoard\(\{ cafeName,/)
  assert.match(source, /<HomeBoard\s+cafeName=\{cafeName\}/)
})

test("a game search keeps the section and matches the title", () => {
  assert.deepEqual(
    tilesFor("games", [], "dota").map((item) => item.id),
    ["dota2"],
  )
  assert.equal(formatClock(3723), "01:02:03")
  assert.equal(formatClock(0), "00:00:00")
})
