export const APPS = [
  { id: "steam", name: "Steam", group: "apps", blurb: "Library" },
  { id: "discord", name: "Discord", group: "apps", blurb: "Chat" },
  { id: "riot", name: "Riot", group: "apps", blurb: "Riot Client" },
  { id: "epic", name: "Epic", group: "apps", blurb: "Epic Games" },
]

export const GAMES = [
  { id: "valorant", name: "Valorant", group: "games", blurb: "Riot" },
  { id: "gta", name: "GTA", group: "games", blurb: "Steam" },
  { id: "cs2", name: "CS2", group: "games", blurb: "Steam" },
  { id: "dota2", name: "Dota 2", group: "games", blurb: "Steam" },
  { id: "games", name: "All games", group: "games", blurb: "Steam library" },
]

export const HOME = [...APPS, ...GAMES]

export const WARNINGS = [15 * 60, 10 * 60, 5 * 60, 60]

export function fromApi(rows) {
  return (rows || []).map((row) => ({
    id: row.code || row.id,
    name: row.name,
    group: row.group,
    blurb: row.blurb || "",
    genre: row.genre || "",
    publisher: row.publisher || "",
    cover: row.cover_ref || "",
    accountMode: row.account_mode || "own",
    launchUri: row.launch_uri || "",
    installed: row.installed !== false,
    saveFolders: String(row.save_allowlist || "")
      .split(";")
      .map((item) => item.trim())
      .filter(Boolean),
  }))
}

export function savePath(folder, fileName) {
  const root = String(folder || "")
    .replace(/\\/g, "/")
    .replace(/^\/+|\/+$/g, "")
  const name = String(fileName || "")
    .replace(/\\/g, "/")
    .split("/")
    .pop()
  if (!root || !name || name === "." || name === "..") {
    return ""
  }
  return `${root}/${name}`
}

export function hudLines(view) {
  if (!view) {
    return []
  }
  const lines = []
  if (view.paused) {
    lines.push("Paused")
  }
  if (view.screen_locked) {
    lines.push("Floor lock")
  }
  if (view.player_locked) {
    lines.push("PC locked")
  }
  if (view.player_message) {
    lines.push(view.player_message)
  }
  if (view.just_play_message) {
    lines.push(view.just_play_message)
  }
  if (view.wallet_balance_rupees != null && view.wallet_balance_rupees !== "") {
    lines.push(`Wallet ₹${view.wallet_balance_rupees}`)
  }
  if (view.membership_name) {
    lines.push(`Membership ${view.membership_name}`)
  }
  if (view.save_status === "saved") {
    lines.push("Cloud save on this account")
  }
  return lines
}

export function tileNote(item) {
  if (item.installed === false) {
    return "Not installed"
  }
  if (item.accountMode === "just_play") {
    return "Just Play"
  }
  return "Own Account"
}

export function recentTiles(catalog, codes) {
  const byId = new Map((catalog || []).map((item) => [item.id, item]))
  return (codes || []).map((code) => byId.get(code)).filter(Boolean)
}

export function isTitle(item) {
  if (!item || item.group !== "games" || item.installed === false) {
    return false
  }
  const uri = String(item.launchUri || "").toLowerCase()
  if (uri.startsWith("steam://open/") || item.id === "games") {
    return false
  }
  return true
}

export function continueTile(games, recent) {
  return (recent || []).find(isTitle) || (games || []).find(isTitle) || null
}

const COVER_ART = {
  valorant: {
    from: "#ff4655",
    to: "#12080c",
    ink: "#fff",
    mark: "VAL",
    image: "/covers/valorant.png",
    hero: "/covers/valorant.png",
  },
  cs2: {
    from: "#f0a43a",
    to: "#1a2230",
    ink: "#1a1408",
    mark: "CS2",
    image: "/covers/cs2.jpg",
    hero: "/covers/cs2-hero.jpg",
    logo: "/covers/cs2-logo.png",
  },
  dota2: {
    from: "#c23b2e",
    to: "#14080a",
    ink: "#fff",
    mark: "DOTA",
    image: "/covers/dota2.jpg",
    hero: "/covers/dota2-hero.jpg",
    logo: "/covers/dota2-logo.png",
  },
  gta: {
    from: "#4c9a4a",
    to: "#0e160e",
    ink: "#fff",
    mark: "GTA",
    image: "/covers/gta.jpg",
    hero: "/covers/gta-hero.jpg",
    logo: "/covers/gta-logo.png",
  },
  games: {
    from: "#66c0f4",
    to: "#1b2838",
    ink: "#102033",
    mark: "STEAM",
    image: "/covers/games.jpg",
    hero: "/covers/games.jpg",
  },
  steam: {
    from: "#1b2838",
    to: "#66c0f4",
    ink: "#fff",
    mark: "STEAM",
    image: "/covers/steam.jpg",
    hero: "/covers/steam.jpg",
  },
  discord: {
    from: "#5865f2",
    to: "#1b1e3a",
    ink: "#fff",
    mark: "DC",
    image: "/covers/discord.jpg",
    hero: "/covers/discord.jpg",
  },
  riot: {
    from: "#ff4655",
    to: "#1a0d10",
    ink: "#fff",
    mark: "RIOT",
    image: "/covers/riot.jpg",
    hero: "/covers/riot.jpg",
  },
  epic: {
    from: "#2f2f2f",
    to: "#111",
    ink: "#fff",
    mark: "EPIC",
    image: "/covers/epic.jpg",
    hero: "/covers/epic.jpg",
  },
}

function coverUrl(value) {
  const cover = String(value || "").trim()
  if (cover.startsWith("/") || /^https?:\/\//i.test(cover)) {
    return cover
  }
  return ""
}

export const TEMP_TILE_VIDEO = "/videos/temp.mp4"

export function tileVideo(item) {
  const id = String(item?.id || "").trim()
  return id ? `/videos/${id}.mp4` : TEMP_TILE_VIDEO
}

export function coverArt(item) {
  const known = COVER_ART[item?.id]
  const custom = coverUrl(item?.cover)
  const video = tileVideo(item)
  if (known) {
    return custom ? { ...known, image: custom, hero: custom, video } : { ...known, video }
  }
  if (typeof item?.cover === "string" && /^#[0-9a-fA-F]{6}$/.test(item.cover)) {
    return { from: item.cover, to: "#10131a", ink: "#fff", mark: (item.name || "GD").slice(0, 3).toUpperCase() }
  }
  const hues = ["#1d4ed8", "#7c3aed", "#0f766e", "#b45309", "#be123c", "#0369a1", "#4338ca"]
  const id = item?.id || "gd"
  const from = hues[[...id].reduce((sum, char) => sum + char.charCodeAt(0), 0) % hues.length]
  return {
    from,
    to: "#10131a",
    ink: "#fff",
    mark: (item?.name || "GD").slice(0, 3).toUpperCase(),
    image: custom || undefined,
    hero: custom || undefined,
    video,
  }
}

export function launcherKey(item) {
  const blob = `${item?.id || ""} ${item?.blurb || ""} ${item?.launchUri || ""} ${item?.publisher || ""}`.toLowerCase()
  if (blob.includes("steam")) {
    return "Steam"
  }
  if (blob.includes("riot")) {
    return "Riot"
  }
  if (blob.includes("epic")) {
    return "Epic"
  }
  if (blob.includes("discord")) {
    return "Discord"
  }
  return item?.blurb || "Other"
}

export function filterKeys(tiles) {
  return [...new Set((tiles || []).map(launcherKey).filter(Boolean))]
}

export function remainingNow(view, receivedAt, now = Date.now()) {
  const remaining = Math.max(0, view?.remaining_seconds ?? 0)
  if (!view?.clock_started || view?.paused || remaining <= 0) {
    return remaining
  }
  const elapsed = Math.max(0, Math.floor((now - (receivedAt || now)) / 1000))
  return Math.max(0, remaining - elapsed)
}

export function tilesFor(nav, catalog, query = "") {
  const items = catalog && catalog.length ? catalog : HOME
  const scoped =
    nav === "apps" ? items.filter((item) => item.group === "apps") : nav === "games" ? items.filter((item) => item.group === "games") : items
  const needle = query.trim().toLowerCase()
  if (!needle) {
    return scoped
  }
  return scoped.filter((item) => `${item.name} ${item.blurb || ""}`.toLowerCase().includes(needle))
}

export function headingFor(nav) {
  if (nav === "apps") {
    return "Apps"
  }
  if (nav === "games") {
    return "Games"
  }
  return "Home"
}

export function formatRemain(seconds) {
  const value = Math.max(0, seconds || 0)
  const hours = Math.floor(value / 3600)
  const minutes = Math.floor((value % 3600) / 60)
  const secs = value % 60
  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, "0")}m`
  }
  return `${minutes}m ${String(secs).padStart(2, "0")}s`
}

export function nextTimeWarning(remaining, playing, seenMarks) {
  const seen = new Set(seenMarks)
  if (!playing || remaining == null || remaining <= 0 || remaining > WARNINGS[0]) {
    return { replace: true, text: "", seen: [] }
  }
  for (const mark of WARNINGS) {
    if (remaining <= mark && !seen.has(mark)) {
      seen.add(mark)
      return {
        replace: true,
        text: `${formatRemain(mark)} left remaining. Recharge at the desk to keep playing.`,
        seen: [...seen],
      }
    }
  }
  return { replace: false, text: "", seen: [...seen] }
}

export function formatClock(seconds) {
  const value = Math.max(0, Math.floor(seconds || 0))
  const hours = Math.floor(value / 3600)
  const minutes = Math.floor((value % 3600) / 60)
  const secs = value % 60
  return [hours, minutes, secs].map((part) => String(part).padStart(2, "0")).join(":")
}
