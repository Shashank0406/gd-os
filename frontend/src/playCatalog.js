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
  }))
}

export function tilesFor(nav, catalog) {
  const items = catalog && catalog.length ? catalog : HOME
  if (nav === "apps") {
    return items.filter((item) => item.group === "apps")
  }
  if (nav === "games") {
    return items.filter((item) => item.group === "games")
  }
  return items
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
