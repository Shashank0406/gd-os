import { useEffect, useState } from "react"

import { api } from "./api.js"
import { formatUse, hourLabel, money, reportCsv } from "./reports.js"

export function Reports({ token, venue, onUnauthorized }) {
  const [day, setDay] = useState("")
  const [report, setReport] = useState(null)
  const [error, setError] = useState("")
  const symbol = venue?.currency_symbol || "₹"

  async function load(nextDay) {
    try {
      const path = nextDay ? `/reports/day?date=${nextDay}` : "/reports/day"
      const next = await api(path, { token })
      setReport(next)
      setDay(next.date)
      setError("")
    } catch (err) {
      if (err.status === 401) {
        onUnauthorized()
        return
      }
      setError(err.message)
    }
  }

  useEffect(() => {
    load("")
  }, [token])

  function download() {
    if (!report) {
      return
    }
    const blob = new Blob([reportCsv(report, symbol)], { type: "text/csv;charset=utf-8" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `gdos-report-${report.date}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  const peak = Math.max(0, ...(report?.revenue_by_hour || []).map((row) => Number(row.amount_rupees) || 0))

  return (
    <div className="group reports">
      <div className="reports-head">
        <div>
          <h2>Day report</h2>
          <p className="takings">Occupancy, takings by hour and pack, and staff actions for one café day.</p>
        </div>
        <div className="reports-tools">
          <label>
            Date
            <input
              type="date"
              value={day}
              onChange={(event) => {
                const next = event.target.value
                setDay(next)
                if (next) {
                  load(next)
                }
              }}
            />
          </label>
          <button type="button" className="secondary" onClick={download} disabled={!report}>
            Download CSV
          </button>
        </div>
      </div>
      {error ? <p className="error">{error}</p> : null}
      {report ? (
        <>
          <div className="stat-row">
            <p className="stat">Takings {money(symbol, report.takings.total_rupees)}</p>
            <p className="stat">Occupancy {report.occupancy.occupancy_percent}%</p>
            <p className="stat">Used {formatUse(report.occupancy.occupied_seconds)}</p>
            <p className="stat">Staff actions {report.staff_actions.total}</p>
          </div>
          <div className="report-grid">
            <section>
              <h3>Revenue by hour</h3>
              <div className="hour-bars">
                {report.revenue_by_hour.map((row) => {
                  const amount = Number(row.amount_rupees) || 0
                  const width = peak > 0 ? Math.max(amount > 0 ? 6 : 0, Math.round((amount / peak) * 100)) : 0
                  return (
                    <div className="hour-row" key={row.hour}>
                      <span>{hourLabel(row.hour)}</span>
                      <div className="hour-track">
                        <i style={{ width: `${width}%` }} />
                      </div>
                      <strong>{money(symbol, row.amount_rupees)}</strong>
                    </div>
                  )
                })}
              </div>
            </section>
            <section>
              <h3>Revenue by pack</h3>
              {report.revenue_by_package.length === 0 ? <p className="hint">No sales on this day.</p> : null}
              {report.revenue_by_package.map((row) => (
                <p key={`${row.kind}-${row.code}`} className="report-line">
                  <span>
                    {row.name} · {row.count}
                  </span>
                  <strong>{money(symbol, row.amount_rupees)}</strong>
                </p>
              ))}
              <h3>Staff actions</h3>
              {report.staff_actions.by_actor.length === 0 ? <p className="hint">No staff actions on this day.</p> : null}
              {report.staff_actions.by_actor.map((row) => (
                <p key={row.username} className="report-line">
                  <span>{row.username}</span>
                  <strong>{row.count}</strong>
                </p>
              ))}
              {report.staff_actions.recent.slice(0, 8).map((row) => (
                <p key={`${row.created_at_local}-${row.action}-${row.detail || ""}`} className="takings">
                  {row.created_at_local.slice(11, 16)} · {row.actor_username} · {row.action}
                </p>
              ))}
            </section>
          </div>
        </>
      ) : null}
    </div>
  )
}
