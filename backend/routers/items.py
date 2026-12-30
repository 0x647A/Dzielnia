from datetime import date

from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from database import get_db
from config import render, CATEGORIES
import models
import auth as auth_utils

router = APIRouter(dependencies=[Depends(auth_utils.verify_csrf_token)])


@router.get("/items")
def items_list(request: Request, db: Session = Depends(get_db)):
    user = auth_utils.get_session_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)

    category = request.query_params.get("category", "")
    query = db.query(models.Item)
    if category:
        query = query.filter(models.Item.category == category)
    items = query.all()

    flash = auth_utils.pop_flash(request)
    return render(request, "items/list.html", {
        "user": user,
        "items": items,
        "flash": flash,
        "active_category": category,
        "categories": CATEGORIES,
    })


@router.get("/items/{item_id}")
def item_detail(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = auth_utils.get_session_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)

    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        return RedirectResponse("/items", status_code=302)

    flash = auth_utils.pop_flash(request)
    return render(request, "items/detail.html", {
        "user": user,
        "item": item,
        "flash": flash,
        "today": date.today().isoformat(),
    })


@router.post("/items/{item_id}/reserve")
async def reserve_item(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = auth_utils.get_session_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=302)

    form = await request.form()
    date_from_str = str(form.get("date_from", ""))
    date_to_str = str(form.get("date_to", ""))
    is_htmx = request.headers.get("HX-Request") == "true"

    item = db.query(models.Item).filter(models.Item.id == item_id).first()

    def error(error_key: str):
        if is_htmx:
            return render(request, "items/_reservation_result.html", {"error_key": error_key})
        auth_utils.set_flash(request, error_key, "error")
        return RedirectResponse(f"/items/{item_id}", status_code=302)

    def success():
        if is_htmx:
            return render(request, "items/_reservation_result.html", {"success": True})
        auth_utils.set_flash(request, "flash.reservation_submitted", "success")
        return RedirectResponse(f"/items/{item_id}", status_code=302)

    if not date_from_str or not date_to_str:
        return error("error.select_dates")

    try:
        date_from = date.fromisoformat(date_from_str)
        date_to = date.fromisoformat(date_to_str)
    except ValueError:
        return error("error.invalid_date_format")

    if date_from > date_to:
        return error("error.date_order")
    if date_from < date.today():
        return error("error.past_date")
    if not item or not item.available:
        return error("error.item_unavailable")

    def approved_conflict_exists() -> bool:
        return db.query(models.Reservation).filter(
            models.Reservation.item_id == item_id,
            models.Reservation.status == models.ReservationStatus.approved,
            models.Reservation.date_from <= date_to,
            models.Reservation.date_to >= date_from,
        ).first() is not None

    # Only approved reservations block an item. New requests are "pending", so
    # two users can ask for the same dates; the admin approval step checks the
    # overlap again (see routers/admin.py).
    if approved_conflict_exists():
        return error("error.date_conflict")

    db.add(models.Reservation(
        item_id=item_id,
        user_id=user.id,
        date_from=date_from,
        date_to=date_to,
        status=models.ReservationStatus.pending,
    ))
    db.commit()
    return success()
