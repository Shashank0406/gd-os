"""Verify a Google ID token for café GD accounts."""

import httpx

from app.core.config import get_settings
from app.services.customers import CustomerError


def google_configured() -> bool:
    return bool(get_settings().google_client_id.strip())


def verify_google_id_token(id_token: str) -> dict[str, str]:
    client_id = get_settings().google_client_id.strip()
    if not client_id:
        raise CustomerError(503, "Google sign-in is not configured")
    try:
        response = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": id_token},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise CustomerError(503, "Google sign-in is unreachable") from exc
    if response.status_code != 200:
        raise CustomerError(401, "Google sign-in failed")
    data = response.json()
    if data.get("aud") != client_id:
        raise CustomerError(401, "Google sign-in failed")
    if str(data.get("email_verified")).lower() != "true":
        raise CustomerError(401, "Google email is not verified")
    email = str(data.get("email") or "").strip().lower()
    subject = str(data.get("sub") or "").strip()
    if not email or not subject:
        raise CustomerError(401, "Google sign-in failed")
    return {
        "sub": subject,
        "email": email,
        "name": str(data.get("name") or email.split("@")[0]),
    }
