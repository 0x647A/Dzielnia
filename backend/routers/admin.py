import math
import re
from urllib.parse import urlparse

from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session, joinedload

from database import get_db
from config import render, CATEGORIES
import models
import auth as auth_utils

router = APIRouter(prefix="/admin", dependencies=[Depends(auth_utils.verify_csrf_token)])

RESOLVED_PER_PAGE = 10


# A simple sanity check (something@domain.tld), not full RFC 5322 validation.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _valid_image_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and bool(parsed.netloc)


def _parse_item_form(form) -> tuple[dict, str | None]:
    """Read and validate the item form. Returns (fields, error_key or None)."""
    fields = {
        "name": str(form.get("name", "")).strip(),
        "name_en": str(form.get("name_en", "")).strip() or None,
        "description": str(form.get("description", "")).strip() or None,
        "description_en": str(form.get("description_en", "")).strip() or None,
        "category": str(form.get("category", "")).strip() or None,
        "image_url": str(form.get("image_url", "")).strip() or None,
        "available": form.get("available") == "on",
    }
    limits = {"name": 200, "name_en": 200, "description": 1000, "description_en": 1000, "image_url": 500}

    if not fields["name"]:
        return fields, "error.name_required"
    for key, max_len in limits.items():
        if fields[key] and len(fields[key]) > max_len:
            return fields, "error.value_too_long"
    if fields["category"] and fields["category"] not in CATEGORIES:
        return fields, "error.category_invalid"
    if fields["image_url"] and not _valid_image_url(fields["image_url"]):
        return fields, "error.image_url_invalid"
    return fields, None


def _user_form_error(name: str, email: str) -> str | None:
    """Validation shared by the create and edit user forms."""
    if not name:
        return "error.name_required"
    if len(name) > 100:
        return "error.value_too_long"
    if not email:
        return "error.email_required"
    if len(email) > 255:
        return "error.value_too_long"
    if not _EMAIL_RE.match(email):
        return "error.email_invalid"
    return None


# Items

@router.get("/items")
def admin_items(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    items = db.query(models.Item).all()
    flash = auth_utils.pop_flash(request)
    return render(request, "admin/items/list.html", {
        "user": user, "items": items, "flash": flash,
    })


@router.get("/items/new")
def admin_new_item(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
):
    return render(request, "admin/items/form.html", {
        "user": user, "item": None, "categories": CATEGORIES,
    })


@router.post("/items")
async def admin_create_item(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    fields, error_key = _parse_item_form(await request.form())
    if error_key:
        return render(request, "admin/items/form.html", {
            "user": user, "item": None, "categories": CATEGORIES, "error_key": error_key,
        })

    db.add(models.Item(**fields))
    db.commit()
    auth_utils.set_flash(request, "flash.item_added")
    return RedirectResponse("/admin/items", status_code=302)


@router.get("/items/{item_id}/edit")
def admin_edit_item(
    item_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        return RedirectResponse("/admin/items", status_code=302)
    return render(request, "admin/items/form.html", {
        "user": user, "item": item, "categories": CATEGORIES,
    })


@router.post("/items/{item_id}")
async def admin_update_item(
    item_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not item:
        return RedirectResponse("/admin/items", status_code=302)

    fields, error_key = _parse_item_form(await request.form())
    if error_key:
        return render(request, "admin/items/form.html", {
            "user": user, "item": item, "categories": CATEGORIES, "error_key": error_key,
        })

    for key, value in fields.items():
        setattr(item, key, value)
    db.commit()

    auth_utils.set_flash(request, "flash.changes_saved")
    return RedirectResponse("/admin/items", status_code=302)


@router.delete("/items/{item_id}")
def admin_delete_item(
    item_id: int,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if item:
        db.delete(item)
        db.commit()
    return Response(content="", status_code=200)


# Reservations

@router.get("/reservations")
def admin_reservations(
    request: Request,
    page: int = 1,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    pending = (
        db.query(models.Reservation)
        .options(joinedload(models.Reservation.item), joinedload(models.Reservation.user))
        .filter(models.Reservation.status == models.ReservationStatus.pending)
        .order_by(models.Reservation.created_at.desc())
        .all()
    )

    resolved_q = (
        db.query(models.Reservation)
        .options(joinedload(models.Reservation.item), joinedload(models.Reservation.user))
        .filter(models.Reservation.status != models.ReservationStatus.pending)
        .order_by(models.Reservation.created_at.desc())
    )
    resolved_total = resolved_q.count()
    total_pages = max(1, math.ceil(resolved_total / RESOLVED_PER_PAGE))
    page = max(1, min(page, total_pages))
    resolved = resolved_q.offset((page - 1) * RESOLVED_PER_PAGE).limit(RESOLVED_PER_PAGE).all()

    return render(request, "admin/reservations/list.html", {
        "user": user,
        "pending": pending,
        "resolved": resolved,
        "resolved_total": resolved_total,
        "page": page,
        "total_pages": total_pages,
    })


@router.post("/reservations/{reservation_id}/approve")
def admin_approve(
    reservation_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    return _set_status(reservation_id, models.ReservationStatus.approved, request, db)


@router.post("/reservations/{reservation_id}/reject")
def admin_reject(
    reservation_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    return _set_status(reservation_id, models.ReservationStatus.rejected, request, db)


def _set_status(
    reservation_id: int,
    new_status: models.ReservationStatus,
    request: Request,
    db: Session,
):
    reservation = (
        db.query(models.Reservation)
        .options(joinedload(models.Reservation.item), joinedload(models.Reservation.user))
        .filter(models.Reservation.id == reservation_id)
        .first()
    )
    if not reservation:
        return Response(status_code=404)

    error_key = None
    if new_status == models.ReservationStatus.approved:

        def approved_conflict_exists() -> bool:
            return db.query(models.Reservation).filter(
                models.Reservation.item_id == reservation.item_id,
                models.Reservation.status == models.ReservationStatus.approved,
                models.Reservation.date_from <= reservation.date_to,
                models.Reservation.date_to >= reservation.date_from,
                models.Reservation.id != reservation_id,
            ).first() is not None

        if approved_conflict_exists():
            error_key = "error.admin_conflict"

    if not error_key:
        reservation.status = new_status
        db.flush()

        # Check again after flush, in case another admin approved an overlapping reservation at the same time
        if new_status == models.ReservationStatus.approved and approved_conflict_exists():
            db.rollback()
            error_key = "error.admin_conflict"
        else:
            db.commit()
            db.refresh(reservation)

    return render(request, "admin/reservations/_card.html", {
        "r": reservation,
        "error_key": error_key,
    })


# Users

@router.get("/users")
def admin_users(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(models.User).order_by(models.User.name).all()
    flash = auth_utils.pop_flash(request)
    return render(request, "admin/users/list.html", {
        "user": user, "users": users, "flash": flash,
    })


@router.get("/users/new")
def admin_new_user(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
):
    return render(request, "admin/users/form.html", {
        "user": user, "edited_user": None,
    })


@router.post("/users")
async def admin_create_user(
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    form = await request.form()
    name     = str(form.get("name", "")).strip()
    email    = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))
    role     = str(form.get("role", "user"))

    def error(key: str):
        return render(request, "admin/users/form.html", {
            "user": user, "edited_user": None,
            "form_data": {"name": name, "email": email, "role": role},
            "error_key": key,
        })

    if error_key := _user_form_error(name, email): return error(error_key)
    if not password:                       return error("error.password_required")
    if len(password) < 8:                  return error("error.password_too_short")
    if len(password.encode("utf-8")) > 72: return error("error.password_too_long")
    if db.query(models.User).filter(models.User.email == email).first():
        return error("error.email_taken")

    role_enum = models.UserRole.superuser if role == "superuser" else models.UserRole.user
    db.add(models.User(
        name=name, email=email,
        hashed_password=auth_utils.hash_password(password),
        role=role_enum,
    ))
    db.commit()
    auth_utils.set_flash(request, "flash.user_added")
    return RedirectResponse("/admin/users", status_code=302)


@router.get("/users/{user_id}/edit")
def admin_edit_user(
    user_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    edited_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not edited_user:
        return RedirectResponse("/admin/users", status_code=302)
    return render(request, "admin/users/form.html", {
        "user": user, "edited_user": edited_user,
    })


@router.post("/users/{user_id}")
async def admin_update_user(
    user_id: int,
    request: Request,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    edited_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not edited_user:
        return RedirectResponse("/admin/users", status_code=302)

    form = await request.form()
    name     = str(form.get("name", "")).strip()
    email    = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))
    role     = str(form.get("role", "user"))

    def error(key: str):
        return render(request, "admin/users/form.html", {
            "user": user, "edited_user": edited_user,
            "form_data": {"name": name, "email": email, "role": role},
            "error_key": key,
        })

    if error_key := _user_form_error(name, email): return error(error_key)
    if password and len(password) < 8:                  return error("error.password_too_short")
    if password and len(password.encode("utf-8")) > 72: return error("error.password_too_long")
    if db.query(models.User).filter(
        models.User.email == email,
        models.User.id != user_id,
    ).first():
        return error("error.email_taken")

    edited_user.name = name
    edited_user.email = email
    if password:
        edited_user.hashed_password = auth_utils.hash_password(password)
        auth_utils.new_session_token(edited_user)
    # Admin cannot change their own role (would risk locking themselves out)
    if edited_user.id != user.id:
        edited_user.role = models.UserRole.superuser if role == "superuser" else models.UserRole.user

    db.commit()
    auth_utils.set_flash(request, "flash.changes_saved")
    return RedirectResponse("/admin/users", status_code=302)


@router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: int,
    user: models.User = Depends(auth_utils.require_admin),
    db: Session = Depends(get_db),
):
    if user_id == user.id:
        return Response(status_code=422)

    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        return Response(status_code=404)

    # Prevent deleting the last superuser
    if target.role == models.UserRole.superuser:
        admin_count = db.query(models.User).filter(
            models.User.role == models.UserRole.superuser
        ).count()
        if admin_count <= 1:
            return Response(status_code=422)

    db.delete(target)
    db.commit()
    return Response(content="", status_code=200)
