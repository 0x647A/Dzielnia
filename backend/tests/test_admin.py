"""Tests for admin access control and core admin operations."""
from datetime import date, timedelta

import models
from helpers import csrf, login_as


def test_admin_route_requires_auth(client):
    resp = client.get("/admin/items", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_regular_user_cannot_access_admin(client, user):
    login_as(client, user.email, "UserPass1!")
    resp = client.get("/admin/items", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "/items"


def test_admin_can_view_items(client, admin):
    login_as(client, admin.email, "AdminPass1!")
    resp = client.get("/admin/items")
    assert resp.status_code == 200


def test_admin_can_view_reservations(client, admin):
    login_as(client, admin.email, "AdminPass1!")
    resp = client.get("/admin/reservations")
    assert resp.status_code == 200


def test_admin_create_item_succeeds(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/items")
    resp = client.post(
        "/admin/items",
        data={"name": "Młotek", "category": "tools", "available": "on", "_csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "/admin/items"
    assert db.query(models.Item).filter(models.Item.name == "Młotek").first() is not None


def test_admin_create_item_requires_name(client, admin):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/items/new")
    resp = client.post(
        "/admin/items",
        data={"name": "", "_csrf_token": token},
    )
    assert resp.status_code == 200
    # Error page is re-rendered (not a redirect)
    assert "error" in resp.text.lower() or "wymagana" in resp.text.lower()


def test_admin_create_item_rejects_http_image_url(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/items/new")
    resp = client.post(
        "/admin/items",
        data={
            "name": "Test",
            "image_url": "http://example.com/image.jpg",  # http, not https
            "_csrf_token": token,
        },
    )
    assert resp.status_code == 200  # form re-rendered with error, no redirect
    assert db.query(models.Item).count() == 0


def test_admin_cannot_delete_self(client, admin):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/users")
    resp = client.delete(
        f"/admin/users/{admin.id}",
        headers={"X-CSRF-Token": token},
    )
    assert resp.status_code == 422


def test_admin_create_and_delete_user(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")

    # Create
    token = csrf(client, "/admin/users/new")
    resp = client.post(
        "/admin/users",
        data={
            "name": "Nowy", "email": "nowy@test.local",
            "password": "Nowypass1!", "role": "user",
            "_csrf_token": token,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302

    new_user = db.query(models.User).filter(models.User.email == "nowy@test.local").first()
    assert new_user is not None

    # Delete
    token = csrf(client, "/admin/users")
    resp = client.delete(
        f"/admin/users/{new_user.id}",
        headers={"X-CSRF-Token": token},
    )
    assert resp.status_code == 200
    db.expire_all()
    assert db.query(models.User).filter(models.User.email == "nowy@test.local").first() is None


def test_admin_approve_reservation(client, admin, user, item, db):
    reservation = models.Reservation(
        item_id=item.id,
        user_id=user.id,
        date_from=date.today() + timedelta(days=1),
        date_to=date.today() + timedelta(days=3),
        status=models.ReservationStatus.pending,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    rid = reservation.id

    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/reservations")
    resp = client.post(
        f"/admin/reservations/{rid}/approve",
        data={"_csrf_token": token},
    )
    assert resp.status_code == 200

    db.expire_all()
    updated = db.query(models.Reservation).filter(models.Reservation.id == rid).first()
    assert updated.status == models.ReservationStatus.approved




def test_admin_cannot_create_item_with_unknown_category(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/items")
    resp = client.post(
        "/admin/items",
        data={"name": "Młotek", "category": "weapons", "_csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 200  # form shown again with an error
    assert db.query(models.Item).count() == 0


def test_admin_can_update_item(client, admin, item, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/items")
    resp = client.post(
        f"/admin/items/{item.id}",
        data={"name": "Wiertarka udarowa", "category": "tools", "_csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    db.refresh(item)
    assert item.name == "Wiertarka udarowa"
    assert item.available is False  # checkbox not sent


def test_admin_cannot_create_user_with_invalid_email(client, admin, db):
    login_as(client, admin.email, "AdminPass1!")
    token = csrf(client, "/admin/users")
    resp = client.post(
        "/admin/users",
        data={"name": "Ola", "email": "not-an-email", "password": "Password1", "_csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 200
    assert db.query(models.User).filter(models.User.name == "Ola").count() == 0
