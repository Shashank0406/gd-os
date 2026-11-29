export const APPS = [
  { id: "steam", name: "Steam", group: "apps", blurb: "Library" },
  { id: "discord", name: "Discord", group: "apps", blurb: "Chat" },
  { id: "riot", name: "Riot", group: "apps", blurb: "Riot Client" },
]

export const GAMES = [
  { id: "valorant", name: "Valorant", group: "games", blurb: "Riot" },
  { id: "gta", name: "GTA", group: "games", blurb: "Steam" },
  { id: "games", name: "All games", group: "games", blurb: "Steam library" },
]

export const HOME = [...APPS, ...GAMES]

export const WARNINGS = [15 * 60, 10 * 60, 5 * 60, 60]

export function tilesFor(nav) {
  if (nav === "apps") {
    return APPS
  }
  if (nav === "games") {
    return GAMES
  }
  return HOME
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
