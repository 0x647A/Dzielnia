import hmac
import secrets
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

import models
from database import get_db


class AdminRequired(Exception):
    """Raised by require_admin() when the user is missing or not a superuser."""
    def __init__(self, url: str):
        self.url = url


def require_admin(request: Request, db: Session = Depends(get_db)) -> models.User:
    """FastAPI dependency: return the admin user or raise AdminRequired."""
    user = get_session_user(request, db)
    if not user:
        raise AdminRequired("/login")
    if user.role != models.UserRole.superuser:
        raise AdminRequired("/items")
    return user


# bcrypt uses at most 72 bytes of a password. bcrypt>=5 raises ValueError for
# longer input instead of silently truncating it, so we check the length first.
BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    encoded = password.encode()
    if len(encoded) > BCRYPT_MAX_BYTES:
        # The admin forms reject such passwords earlier with a translated
        # message; this guard protects any other caller.
        raise ValueError(f"Password is longer than {BCRYPT_MAX_BYTES} bytes.")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    encoded = plain.encode()
    if len(encoded) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(encoded, hashed.encode())


# A dummy hash. When the email doesn't exist, we still check the password
# against this hash, so the response takes about as long as for a real user.
# Otherwise the response time would show which emails are registered.
DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt()).decode()


def get_session_user(request: Request, db: Session) -> Optional[models.User]:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        return None
    # Every login sets session_token, so a session without a matching token is
    # not valid. This also covers a new user who got the id of a deleted user
    # (SQLite can reuse ids) and has no token yet.
    stored_token = request.session.get("session_token")
    if not user.session_token or not stored_token:
        return None
    if not hmac.compare_digest(user.session_token, stored_token):
        return None
    return user


def new_session_token(user: models.User) -> str:
    """Rotate the user's session token. Caller must db.commit() afterwards."""
    token = secrets.token_hex(32)
    user.session_token = token
    return token


def set_flash(request: Request, message: str, type: str = "success") -> None:
    request.session["flash"] = {"message": message, "type": type}


def pop_flash(request: Request) -> Optional[dict]:
    return request.session.pop("flash", None)


# CSRF

def get_csrf_token(request: Request) -> str:
    """Return (or lazily create) the CSRF token stored in the session."""
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        request.session["csrf_token"] = token
    return token


async def verify_csrf_token(request: Request) -> None:
    """
    FastAPI dependency: raise HTTP 403 when the CSRF token is wrong.

    Accepts the token as:
      - X-CSRF-Token header   (HTMX injects this via htmx:configRequest)
      - _csrf_token form field (regular HTML form POSTs)

    Starlette caches request.form() in request._form, so reading it here
    does NOT prevent the calling endpoint from reading the form again.
    """
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return

    session_token = request.session.get("csrf_token")
    if not session_token:
        raise HTTPException(status_code=403, detail="CSRF session token missing")

    # HTMX (and any JS client) sends the token as a request header
    submitted = request.headers.get("X-CSRF-Token", "")

    if not submitted:
        # Normal HTML form: the token is a hidden field in the body.
        # Starlette caches the parsed form in request._form so the endpoint
        # can call request.form() again and receive the same FormData object.
        form = await request.form()
        submitted = str(form.get("_csrf_token", ""))

    if not submitted or not hmac.compare_digest(submitted, session_token):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
