import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from slowapi.errors import RateLimitExceeded

from database import run_migrations
from auth import AdminRequired
from config import render
from limiter import limiter
from routers.auth import router as auth_router
from routers.items import router as items_router
from routers.reservations import router as reservations_router
from routers.admin import router as admin_router
from routers.lang import router as lang_router

# Update the database schema with Alembic (we don't use create_all). Nothing
# happens when the database is already up to date. With several server
# processes it is better to run `alembic upgrade head` once before starting.
run_migrations()

HTTPS_ONLY = os.getenv("HTTPS_ONLY", "false").lower() == "true"

_SECRET_FILE = Path(__file__).parent / ".secret_key"


def _load_or_create_local_secret() -> str:
    """Return the local development key from .secret_key, or create it.

    Used only when SECRET_KEY is not set and the app is not in production. The
    file is in .gitignore, so the key stays on this computer. Because the key is
    saved, users stay logged in after a restart (also with uvicorn --reload).
    """
    if _SECRET_FILE.exists():
        existing = _SECRET_FILE.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    key = secrets.token_hex(32)
    _SECRET_FILE.write_text(key, encoding="utf-8")
    try:
        _SECRET_FILE.chmod(0o600)  # only the owner can read it (ignored on Windows)
    except OSError:
        pass
    return key


# SECRET_KEY signs the session cookies. If someone knows the key, they can
# fake a session and log in as any user, so there is no default key in the code.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    if HTTPS_ONLY:
        raise RuntimeError(
            "SECRET_KEY must be set in production (HTTPS_ONLY=true). Generate one:\n"
            '  python -c "import secrets; print(secrets.token_hex(32))"\n'
            "then add it to your .env file (see .env.example)."
        )
    SECRET_KEY = _load_or_create_local_secret()
    print(
        "WARNING: SECRET_KEY is not set, using an auto-generated key "
        "from .secret_key. Set SECRET_KEY explicitly before deploying."
    )

# API docs are off: Swagger UI and ReDoc load files from a CDN (the app should
# work offline), and without /openapi.json the list of routes is not public.
app = FastAPI(title="Dzielnia", docs_url=None, redoc_url=None, openapi_url=None)

# Login rate limiter (in memory, per IP address)
app.state.limiter = limiter

async def _rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return render(request, "login.html", {"error_key": "error.rate_limited"}, status_code=429)

async def _admin_required_handler(request: Request, exc: AdminRequired):
    return RedirectResponse(exc.url, status_code=302)

app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
app.add_exception_handler(AdminRequired, _admin_required_handler)

# Static files (Tailwind CSS and HTMX) are in the repo, so no CDN is needed
app.mount("/static", StaticFiles(directory="static"), name="static")

# Session middleware: HMAC-signed cookie, 7-day lifetime
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=60 * 60 * 24 * 7,
    https_only=HTTPS_ONLY,
)

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # script-src needs 'unsafe-inline' for the small inline scripts (dark mode
        # and HTMX config). All user data in templates is escaped by Jinja2.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self'; "
            "img-src 'self' https: data:; "
            "font-src 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none';"
        )
        return response

app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth_router)
app.include_router(items_router)
app.include_router(reservations_router)
app.include_router(admin_router)
app.include_router(lang_router)


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse("/items", status_code=302)
