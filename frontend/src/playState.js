export function stationScreen({ view, unreachable }) {
  const station = view ? view.station_code : null
  if (unreachable) {
    return {
      station,
      waiting: true,
      session: null,
      notice: "The café server is unreachable.",
    }
  }
  if (!view) {
    return { station: null, waiting: false, paused: false, session: null, notice: null }
  }
  if (view.paused) {
    return { station, waiting: false, paused: true, locked: false, session: view, notice: null }
  }
  if (view.screen_locked || view.player_locked) {
    return { station, waiting: false, paused: false, locked: true, session: view, notice: null }
  }
  if (view.desired === "LOCK") {
    return { station, waiting: true, paused: false, locked: false, session: null, notice: null }
  }
  return { station, waiting: false, paused: false, locked: false, session: view, notice: null }
}

export function pairFromLocation(search) {
  const params = new URLSearchParams(search)
  const mac_address = params.get("mac") || ""
  const hardware_uuid = params.get("hardware") || ""
  if (mac_address && hardware_uuid) {
    return { mac_address, hardware_uuid, kiosk: true }
  }
  return null
}
