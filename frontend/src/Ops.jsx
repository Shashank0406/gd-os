import { useEffect, useState } from "react"

import { api } from "./api.js"

export function Ops({ token, onUnauthorized }) {
  const [health, setHealth] = useState(null)
  const [ready, setReady] = useState(null)
  const [error, setError] = useState("")

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const [nextHealth, nextReady] = await Promise.all([api("/health"), api("/ready")])
        if (!cancelled) {
          setHealth(nextHealth)
          setReady(nextReady)
          setError("")
        }
      } catch (err) {
        if (err.status === 401) {
          onUnauthorized()
          return
        }
        if (!cancelled) {
          setError(err.message)
        }
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [token, onUnauthorized])

  return (
    <div className="panel ops">
      <h2>Café server</h2>
      {error ? <p className="error">{error}</p> : null}
      <div className="stat-row">
        <p className="stat">Version {health?.version || "—"}</p>
        <p className="stat">API {health?.status || "—"}</p>
        <p className="stat">Database {ready?.database || "—"}</p>
      </div>
      <h3>Backup</h3>
      <p className="takings">On the Windows server, from the repository folder:</p>
      <p className="report-line">
        <code>.\scripts\backup.ps1</code>
      </p>
      <p className="takings">The dump is a SQL file under backups. Restore only with GD_OS_RESTORE_CONFIRM=yes.</p>
      <h3>After a reboot</h3>
      <p className="takings">Docker Desktop should start with Windows. Compose uses restart unless-stopped, so the API and database come back without deleting the volume. Do not run docker compose down -v on the café.</p>
    </div>
  )
}
