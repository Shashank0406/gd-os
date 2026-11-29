/** Preview of a server charge. The API amount is the one that is stored. */

export function chargeRupees(hourlyRate, seconds) {
  if (seconds < 0) {
    throw new Error("Seconds cannot be negative")
  }
  const cents = rupeeCents(hourlyRate)
  const product = BigInt(cents) * BigInt(seconds)
  const divisor = 3600n
  const rounded = (product + divisor / 2n) / divisor
  return formatCents(rounded)
}

export function prepaidDue(hourlyRate, requestedSeconds, incrementSeconds, minimumSeconds) {
  const purchased = Math.max(roundUp(requestedSeconds, incrementSeconds), minimumSeconds)
  return chargeRupees(hourlyRate, purchased)
}

export function sessionChargeRupees(play, elapsedSeconds) {
  if (play.billing_mode === "FREE_PLAY") {
    return "0.00"
  }
  const increment = play.billing_increment_seconds || 60
  const minimum = play.minimum_duration_seconds || 0
  if (play.billing_mode === "POSTPAID" && (play.package_price_rupees == null || play.package_price_rupees === "")) {
    const seconds = Math.max(roundUp(elapsedSeconds, increment), minimum)
    return chargeRupees(play.hourly_rate_rupees, seconds)
  }
  const purchased = play.purchased_seconds || 0
  const base =
    play.package_price_rupees != null && play.package_price_rupees !== ""
      ? play.package_price_rupees
      : chargeRupees(play.hourly_rate_rupees, purchased)
  const extra = elapsedSeconds <= purchased ? 0 : roundUp(elapsedSeconds - purchased, increment)
  if (extra <= 0) {
    return base
  }
  return addRupees(base, chargeRupees(play.hourly_rate_rupees, extra))
}

export function unpaidRupees(due, paid) {
  const left = rupeeCents(due) - rupeeCents(paid || "0.00")
  return formatCents(left < 0n ? 0n : left)
}

function addRupees(left, right) {
  return formatCents(rupeeCents(left) + rupeeCents(right))
}

function roundUp(elapsedSeconds, incrementSeconds) {
  if (elapsedSeconds <= 0) {
    return 0
  }
  return Math.ceil(elapsedSeconds / incrementSeconds) * incrementSeconds
}

function rupeeCents(value) {
  const text = String(value)
  const negative = text.startsWith("-")
  const [whole, fraction = ""] = text.replace("-", "").split(".")
  const cents = BigInt(whole) * 100n + BigInt((fraction + "00").slice(0, 2))
  return negative ? -cents : cents
}

function formatCents(cents) {
  const negative = cents < 0n
  const absolute = negative ? -cents : cents
  const whole = absolute / 100n
  const fraction = (absolute % 100n).toString().padStart(2, "0")
  return `${negative ? "-" : ""}${whole}.${fraction}`
}
