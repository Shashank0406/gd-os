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
