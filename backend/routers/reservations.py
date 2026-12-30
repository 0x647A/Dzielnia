from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session, joinedload

from database import get_db
from config import render
import models
import auth as auth_utils

router = APIRouter(dependencies=[Depends(auth_utils.verify_csrf_token)])


@router.get("/reservations/my")
def my_reservations(request: Request, db: Session = Depends(get_db)):
    user = auth_utils.get_session_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)

    reservations = (
        db.query(models.Reservation)
        .options(joinedload(models.Reservation.item))
        .filter(models.Reservation.user_id == user.id)
        .order_by(models.Reservation.created_at.desc())
        .all()
    )

    return render(request, "reservations/my.html", {
        "user": user,
        "reservations": reservations,
    })


@router.delete("/reservations/{reservation_id}")
def cancel_reservation(reservation_id: int, request: Request, db: Session = Depends(get_db)):
    user = auth_utils.get_session_user(request, db)
    if not user:
        return Response(status_code=401)

    reservation = (
        db.query(models.Reservation)
        .filter(
            models.Reservation.id == reservation_id,
            models.Reservation.user_id == user.id,
        )
        .first()
    )

    # Not found, or it belongs to someone else
    if not reservation:
        return Response(status_code=404)

    # A rejected reservation is already closed, so there is nothing to cancel
    if reservation.status == models.ReservationStatus.rejected:
        return Response(status_code=422)

    db.delete(reservation)
    db.commit()

    # Empty response: HTMX replaces the card with nothing, so it disappears
    return Response(status_code=200)
