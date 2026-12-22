"""Tests for login, logout, and CSRF protection."""
from helpers import csrf, login_as


def test_login_page_accessible(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "Dzielnia" in resp.text


def test_valid_login_redirects_to_items(client, user):
    token = csrf(client)
    resp = client.post(
        "/login",
        data={"email": user.email, "password": "UserPass1!", "_csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "/items"


def test_invalid_password_returns_401(client, user):
    token = csrf(client)
    resp = client.post(
        "/login",
        data={"email": user.email, "password": "wrongpassword", "_csrf_token": token},
    )
    assert resp.status_code == 401


def test_unknown_email_returns_401(client):
    token = csrf(client)
    resp = client.post(
        "/login",
        data={"email": "nobody@test.local", "password": "anything", "_csrf_token": token},
    )
    assert resp.status_code == 401


def test_missing_csrf_returns_403(client, user):
    # No GET /login first → session has no csrf_token → 403 immediately
    resp = client.post(
        "/login",
        data={"email": user.email, "password": "UserPass1!"},
    )
    assert resp.status_code == 403


def test_wrong_csrf_returns_403(client, user):
    client.get("/login")  # creates a real csrf_token in the session
    resp = client.post(
        "/login",
        data={"email": user.email, "password": "UserPass1!", "_csrf_token": "fakefakefake"},
    )
    assert resp.status_code == 403


def test_unauthenticated_access_redirects_to_login(client):
    resp = client.get("/items", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_logged_in_user_redirected_from_login_page(client, user):
    login_as(client, user.email, "UserPass1!")
    resp = client.get("/login", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "/items"


def test_logout_clears_session(client, user):
    login_as(client, user.email, "UserPass1!")
    assert client.get("/items").status_code == 200

    token = csrf(client)  # gets fresh token for the current session
    client.post("/logout", data={"_csrf_token": token}, follow_redirects=False)

    resp = client.get("/items", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_logout_invalidates_a_copied_session_cookie(client, user):
    from fastapi.testclient import TestClient
    from main import app

    login_as(client, user.email, "UserPass1!")
    copied_cookie = client.cookies.get("session")

    token = csrf(client, "/items")
    client.post("/logout", data={"_csrf_token": token}, follow_redirects=False)

    other = TestClient(app, cookies={"session": copied_cookie})
    resp = other.get("/items", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_login_email_is_case_insensitive(client, user):
    login_as(client, user.email.upper(), "UserPass1!")
    assert client.get("/items", follow_redirects=False).status_code == 200


def test_very_long_password_is_rejected_without_error(client, user):
    token = csrf(client)
    resp = client.post(
        "/login",
        data={"email": user.email, "password": "x" * 200, "_csrf_token": token},
    )
    assert resp.status_code == 401
