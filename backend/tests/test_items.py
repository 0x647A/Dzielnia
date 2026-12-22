"""Tests for item reservation logic."""
from datetime import date, timedelta

import models
from helpers import csrf, login_as


def _date(offset_days: int = 0) -> str:
    return (date.today() + timedelta(days=offset_days)).isoformat()


def _reserve(client, item_id: int, date_from: str, date_to: str, token: str) -> object:
    return client.post(
        f"/items/{item_id}/reserve",
        data={"date_from": date_from, "date_to": date_to, "_csrf_token": token},
    )


def test_items_list_requires_auth(client):
    resp = client.get("/items", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_reserve_success_creates_pending_reservation(client, user, item, db):
    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    resp = _reserve(client, item.id, _date(1), _date(4), token)

    assert resp.status_code == 200
    reservation = db.query(models.Reservation).filter(
        models.Reservation.item_id == item.id
    ).first()
    assert reservation is not None
    assert reservation.status == models.ReservationStatus.pending
    assert reservation.user_id == user.id


def test_reserve_past_dates_rejected(client, user, item, db):
    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    _reserve(client, item.id, _date(-5), _date(-1), token)

    assert db.query(models.Reservation).count() == 0


def test_reserve_reversed_dates_rejected(client, user, item, db):
    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    _reserve(client, item.id, _date(5), _date(2), token)  # from > to

    assert db.query(models.Reservation).count() == 0


def test_reserve_unavailable_item_rejected(client, user, db):
    unavailable = models.Item(name="Broken", available=False)
    db.add(unavailable)
    db.commit()
    db.refresh(unavailable)

    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    _reserve(client, unavailable.id, _date(1), _date(3), token)

    assert db.query(models.Reservation).count() == 0


def test_reserve_conflict_with_approved_reservation_rejected(client, user, item, db):
    # Existing approved reservation: days +1 to +4
    db.add(models.Reservation(
        item_id=item.id,
        user_id=user.id,
        date_from=date.today() + timedelta(days=1),
        date_to=date.today() + timedelta(days=4),
        status=models.ReservationStatus.approved,
    ))
    db.commit()

    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    # New request overlaps (+2 to +3)
    _reserve(client, item.id, _date(2), _date(3), token)

    # Only the original approved reservation should exist
    assert db.query(models.Reservation).count() == 1


def test_reserve_non_overlapping_dates_accepted(client, user, item, db):
    # Existing approved reservation: days +1 to +3
    db.add(models.Reservation(
        item_id=item.id,
        user_id=user.id,
        date_from=date.today() + timedelta(days=1),
        date_to=date.today() + timedelta(days=3),
        status=models.ReservationStatus.approved,
    ))
    db.commit()

    login_as(client, user.email, "UserPass1!")
    token = csrf(client)
    # New request is entirely after the approved one (+5 to +7)
    _reserve(client, item.id, _date(5), _date(7), token)

    assert db.query(models.Reservation).count() == 2
