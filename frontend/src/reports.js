export function formatUse(seconds) {
  const total = Math.max(0, Number(seconds) || 0)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours === 0) {
    return `${minutes}m ${String(rest).padStart(2, "0")}s`
  }
  return `${hours}h ${minutes}m`
}

export function hourLabel(hour) {
  return `${String(hour).padStart(2, "0")}:00`
}

export function money(symbol, amount) {
  return `${symbol || "₹"}${amount}`
}

export function reportCsv(report, symbol) {
  const lines = [
    ["GD OS day report", report.date, report.timezone].join(","),
    ["Takings", money(symbol, report.takings.total_rupees)].join(","),
    ["Occupancy percent", report.occupancy.occupancy_percent].join(","),
    ["Occupied", formatUse(report.occupancy.occupied_seconds)].join(","),
    "",
    "Hour,Amount,Payments",
    ...report.revenue_by_hour.map((row) => [hourLabel(row.hour), row.amount_rupees, row.payment_count].join(",")),
    "",
    "Package,Kind,Count,Amount",
    ...report.revenue_by_package.map((row) => [csvCell(row.name), row.kind, row.count, row.amount_rupees].join(",")),
    "",
    "Staff,Actions",
    ...report.staff_actions.by_actor.map((row) => [csvCell(row.username), row.count].join(",")),
  ]
  return `${lines.join("\n")}\n`
}

function csvCell(value) {
  const text = String(value ?? "")
  if (/[",\n]/.test(text)) {
    return `"${text.replaceAll('"', '""')}"`
  }
  return text
}
