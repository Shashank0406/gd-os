import { useEffect, useRef, useState } from "react"

import { api } from "./api.js"

export function useAuthOptions() {
  const [options, setOptions] = useState({ google: false, google_client_id: "", email_verification: false })
  useEffect(() => {
    api("/customers/auth-options")
      .then(setOptions)
      .catch(() => {})
  }, [])
  return options
}

function GoogleMark() {
  return (
    <svg className="google-gd-mark" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 8 3.1l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.7-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 16 19 12 24 12c3.1 0 5.8 1.2 8 3.1l5.7-5.7C34.2 6.1 29.4 4 24 4 16.3 4 9.6 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 10-2 13.6-5.2l-6.3-5.3C29.2 35.1 26.7 36 24 36c-5.3 0-9.7-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.1-4.1 5.5l6.3 5.3C39.2 37.3 44 32 44 24c0-1.3-.1-2.7-.4-3.5z" />
    </svg>
  )
}

export function GoogleSignIn({ clientId, onCredential, onError, caption = "or", label = "Sign in with Google" }) {
  const hostRef = useRef(null)

  useEffect(() => {
    if (!clientId) {
      return undefined
    }
    let cancelled = false
    function render() {
      if (cancelled || !window.google?.accounts?.id || !hostRef.current) {
        return
      }
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: (response) => onCredential(response.credential),
      })
      const host = hostRef.current
      host.innerHTML = ""
      const width = Math.max(240, Math.round(host.getBoundingClientRect().width) || 320)
      window.google.accounts.id.renderButton(host, {
        theme: "filled_blue",
        size: "large",
        width,
        text: "signin_with",
        shape: "rectangular",
      })
    }
    const existing = document.querySelector("script[data-gd-google]")
    if (existing) {
      render()
      return () => {
        cancelled = true
      }
    }
    const script = document.createElement("script")
    script.src = "https://accounts.google.com/gsi/client"
    script.async = true
    script.dataset.gdGoogle = "1"
    script.onload = render
    script.onerror = () => onError("Google sign-in could not load. Check the café internet.")
    document.head.appendChild(script)
    return () => {
      cancelled = true
    }
  }, [clientId, onCredential, onError])

  if (!clientId) {
    return null
  }
  return (
    <div className="google-signin">
      <p className={caption === "or" ? "takings" : "google-continue"}>{caption}</p>
      <div className="google-signin-btn">
        <div className="google-gd" aria-hidden="true">
          <GoogleMark />
          <span>{label}</span>
        </div>
        <div className="google-gis-hit" ref={hostRef} />
      </div>
    </div>
  )
}

export async function finishGoogle(idToken, mobile) {
  return api("/customers/google", { method: "POST", body: mobile ? { id_token: idToken, mobile } : { id_token: idToken } })
}
