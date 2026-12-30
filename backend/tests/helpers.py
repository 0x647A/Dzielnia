"""Shared test helpers (not fixtures)."""
import re

from fastapi.testclient import TestClient


def csrf(client: TestClient, path: str = "/login") -> str:
    """GET a page and extract the CSRF token from the meta tag."""
    resp = client.get(path)
    m = re.search(r'<meta name="csrf-token" content="([^"]+)"', resp.text)
    assert m, f"No CSRF meta tag found on {path} (status={resp.status_code})"
    return m.group(1)


def login_as(client: TestClient, email: str, password: str) -> None:
    """Log in via the HTML form; subsequent requests reuse the session cookie."""
    token = csrf(client)
    resp = client.post(
        "/login",
        data={"email": email, "password": password, "_csrf_token": token},
    )
    assert resp.status_code == 200, (
        f"login_as({email!r}) failed: HTTP {resp.status_code}"
    )
