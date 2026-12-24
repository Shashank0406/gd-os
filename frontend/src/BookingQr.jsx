import { useEffect, useState } from "react"

import { api } from "./api.js"

export function BookingQr() {
  const [link, setLink] = useState(null)
  const [error, setError] = useState("")

  useEffect(() => {
    api("/booking/link")
      .then(setLink)
      .catch((err) => setError(err.message))
  }, [])

  return (
    <div className="panel booking-qr">
      <h2>LAN booking</h2>
      {error ? <p className="error">{error}</p> : null}
      <p className="takings">Players scan this QR on café Wi-Fi, sign in with a GD account, and hold a station. The floor lists those holds.</p>
      {link ? (
        <>
          <img className="booking-qr-img" src="/booking/qr.svg" alt={`QR code for ${link.url}`} />
          <p className="report-line">
            <a href={link.url}>{link.url}</a>
          </p>
        </>
      ) : null}
    </div>
  )
}
