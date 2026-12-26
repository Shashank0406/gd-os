from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.services import customer_email, google_auth, mail


def _client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def test_register_with_email_and_login_with_that_email(db) -> None:
    seed(db)
    client = _client(db)
    try:
        created = client.post(
            "/customers/register",
            json={
                "username": "mail.player",
                "password": "player-pass-1",
                "display_name": "Mail Player",
                "mobile": "9876500831",
                "email": "Mail.Player@Example.Test",
            },
        )
        logged = client.post("/customers/login", json={"username": "mail.player@example.test", "password": "player-pass-1"})
        options = client.get("/customers/auth-options")
    finally:
        app.dependency_overrides.clear()
    assert created.status_code == 201, created.text
    assert created.json()["customer"]["email"] == "mail.player@example.test"
    assert created.json()["customer"]["email_verified"] is True
    assert logged.status_code == 200, logged.text
    assert options.json()["google"] is False
    assert options.json()["email_verification"] is False


def test_smtp_register_waits_for_email_verification(db, monkeypatch) -> None:
    seed(db)
    sent: list[str] = []
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM", "cafe@example.test")
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    monkeypatch.setattr(mail, "smtp_configured", lambda: True)
    monkeypatch.setattr(customer_email, "smtp_configured", lambda: True)
    monkeypatch.setattr(customer_email, "send_email", lambda **kwargs: sent.append(kwargs["body"]))
    client = _client(db)
    try:
        created = client.post(
            "/customers/register",
            json={
                "username": "need.verify",
                "password": "player-pass-1",
                "display_name": "Need Verify",
                "mobile": "9876500832",
                "email": "need.verify@example.test",
            },
        )
        blocked = client.post("/customers/login", json={"username": "need.verify", "password": "player-pass-1"})
        token = sent[0].split("token=")[1].split()[0]
        verified = client.post("/customers/verify-email", json={"token": token})
        logged = client.post("/customers/login", json={"username": "need.verify", "password": "player-pass-1"})
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    assert created.status_code == 201, created.text
    assert created.json()["needs_verification"] is True
    assert created.json()["access_token"] is None
    assert blocked.status_code == 403
    assert verified.status_code == 200, verified.text
    assert logged.status_code == 200, logged.text


def test_google_sign_in_asks_for_mobile_then_creates_the_account(db, monkeypatch) -> None:
    seed(db)
    monkeypatch.setattr(
        google_auth,
        "verify_google_id_token",
        lambda _token: {"sub": "google-sub-1", "email": "google.player@example.test", "name": "Google Player"},
    )
    monkeypatch.setattr("app.api.customers.verify_google_id_token", google_auth.verify_google_id_token)
    client = _client(db)
    try:
        first = client.post("/customers/google", json={"id_token": "x" * 24})
        created = client.post("/customers/google", json={"id_token": "x" * 24, "mobile": "9876500833"})
        again = client.post("/customers/google", json={"id_token": "x" * 24})
    finally:
        app.dependency_overrides.clear()
    assert first.status_code == 200, first.text
    assert first.json()["needs_mobile"] is True
    assert created.status_code == 200, created.text
    assert created.json()["customer"]["email"] == "google.player@example.test"
    assert created.json()["customer"]["has_google"] is True
    assert again.status_code == 200, again.text
    assert again.json()["customer"]["id"] == created.json()["customer"]["id"]
