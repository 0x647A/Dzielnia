from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from database import get_db
from config import render
from limiter import limiter
import models
import auth as auth_utils

router = APIRouter(dependencies=[Depends(auth_utils.verify_csrf_token)])


@router.get("/login")
def login_page(request: Request) -> RedirectResponse:
    if request.session.get("user_id"):
        return RedirectResponse("/items", status_code=302)
    return render(request, "login.html")


@router.post("/login")
@limiter.limit("5/minute")
async def login_submit(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    # Emails are stored in lower case (see routers/admin.py), so compare the same way.
    email = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))

    user = db.query(models.User).filter(models.User.email == email).first()
    # Always run one bcrypt check (the real hash, or a dummy one when the user
    # doesn't exist), so the response time doesn't show which emails exist.
    hashed = user.hashed_password if user else auth_utils.DUMMY_PASSWORD_HASH
    if not auth_utils.verify_password(password, hashed) or not user:
        return render(
            request,
            "login.html",
            {"error_key": "error.invalid_credentials"},
            status_code=401,
        )

    token = auth_utils.new_session_token(user)
    db.commit()
    request.session.clear()
    request.session["user_id"] = user.id
    request.session["session_token"] = token
    return RedirectResponse("/items", status_code=302)


@router.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    # The session cookie is signed but stored only in the browser, so clearing
    # it is not enough: a copied cookie would still work. Rotating the user's
    # session_token makes every existing cookie for this user invalid.
    user = auth_utils.get_session_user(request, db)
    if user:
        auth_utils.new_session_token(user)
        db.commit()
    request.session.clear()
    return RedirectResponse("/login", status_code=302)
