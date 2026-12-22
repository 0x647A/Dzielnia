"""Security tests: rate limit key behind a proxy, password length,
the reservation date check in the database, and a few other checks."""
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

import models
import limiter as limiter_mod
from helpers import csrf, login_as


# Rate limit uses X-Forwarded-For only when TRUST_PROXY is on

def _request(forwarded: str | None, peer: str = "10.0.0.1") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_forwarded_header_ignored_when_proxy_untrusted(monkeypatch):
    monkeypatch.setattr(limiter_mod, "_TRUST_PROXY", False)
    # A fake header must be ignored: we use the real client IP.
    assert limiter_mod._client_ip(_request("1.2.3.4")) == "10.0.0.1"


def test_forwarded_header_used_when_proxy_trusted(monkeypatch):
    monkeypatch.setattr(limiter_mod, "_TRUST_PROXY", True)
    # Behind a trusted proxy we take the left-most forwarded client IP.
    assert limiter_mod._client_ip(_request("1.2.3.4, 10.0.0.1")) == "1.2.3.4"


def test_no_forwarded_header_falls_back_to_peer(monkeypatch):
    monkeypatch.setattr(limiter_mod, "_TRUST_PROXY", True)
    assert limiter_mod._client_ip(_request(None)) == "10.0.0.1"


# bcrypt only accepts passwords up to 72 bytes

def test_admin_create_user_rejects_overlong_password(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/users/new")
    resp = client.post(
        "/admin/users",
        data={
            "name": "Long", "email": "long@test.local",
            "password": "a" * 73,  # one byte over the limit
            "role": "user", "_csrf_token": token,
        },
    )
    assert resp.status_code == 200  # form re-rendered with error, not a redirect
    assert db.query(models.User).filter(models.User.email == "long@test.local").first() is None


def test_admin_create_user_accepts_72_byte_password(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/users/new")
    resp = client.post(
        "/admin/users",
        data={
            "name": "Edge", "email": "edge@test.local",
            "password": "a" * 72,  # exactly at the limit, allowed
            "role": "user", "_csrf_token": token,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert db.query(models.User).filter(models.User.email == "edge@test.local").first() is not None


# Database CHECK(date_from <= date_to)

def test_db_rejects_reversed_reservation_dates(db, user, item):
    db.add(models.Reservation(
        item_id=item.id, user_id=user.id,
        date_from=date.today() + timedelta(days=5),
        date_to=date.today() + timedelta(days=1),  # ends before it starts
        status=models.ReservationStatus.pending,
    ))
    with pytest.raises(IntegrityError):
        db.commit()


def test_db_accepts_valid_reservation_dates(db, user, item):
    db.add(models.Reservation(
        item_id=item.id, user_id=user.id,
        date_from=date.today() + timedelta(days=1),
        date_to=date.today() + timedelta(days=5),
        status=models.ReservationStatus.pending,
    ))
    db.commit()  # must not raise
    assert db.query(models.Reservation).count() == 1


@pytest.mark.parametrize("referer", [
    "https://evil.example//evil.example/phish",
    "https://evil.example/\\evil.example/phish",
])
def test_language_switch_does_not_redirect_to_other_sites(client, user, referer):
    login_as(client, user.email, "UserPass1!")
    token = csrf(client, "/items")
    resp = client.post(
        "/lang/en",
        data={"_csrf_token": token},
        headers={"Referer": referer},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "/items"


def test_hash_password_rejects_passwords_over_72_bytes():
    import auth as auth_utils

    with pytest.raises(ValueError):
        auth_utils.hash_password("x" * 73)
    assert auth_utils.hash_password("x" * 72)


def test_old_cookie_does_not_work_for_new_user_with_reused_id(client, db, user):
    # SQLite can give a deleted user's id to the next new user. The old
    # cookie must not log in as that new account.
    login_as(client, user.email, "UserPass1!")
    old_id = user.id
    db.delete(user)
    db.commit()
    db.add(models.User(
        id=old_id,
        name="New admin",
        email="new@test.local",
        hashed_password="x",
        role=models.UserRole.superuser,
    ))
    db.commit()

    resp = client.get("/admin/users", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "/login"
