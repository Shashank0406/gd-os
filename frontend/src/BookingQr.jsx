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
          {/localhost|127\.0\.0\.1/.test(link.url) ? (
            <p className="error">This QR still points at localhost. Open Office as the café LAN address, or save that address under Venue.</p>
          ) : null}
          <img className="booking-qr-img" src="/booking/qr.svg" alt={`QR code for ${link.url}`} />
          <p className="report-line">
            <a href={link.url}>{link.url}</a>
          </p>
          <p className="takings">Phone must be on café Wi-Fi, not mobile data. Type the LAN link if the scan opens localhost.</p>
        </>
      ) : null}
    </div>
  )
}
