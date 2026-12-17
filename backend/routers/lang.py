from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

import auth as auth_utils

router = APIRouter(tags=["language"], dependencies=[Depends(auth_utils.verify_csrf_token)])

_SUPPORTED = {"pl", "en"}


@router.post("/lang/{code}")
def set_language(code: str, request: Request) -> RedirectResponse:
    """Save the chosen language to the session and redirect back to the calling page."""
    if code in _SUPPORTED:
        request.session["lang"] = code
    referer = request.headers.get("Referer", "")
    parsed = urlparse(referer)
    redirect_to = parsed.path
    # Only redirect to a local path. "//host/..." and "/\host/..." would be read
    # by the browser as a link to another site (open redirect).
    if not redirect_to.startswith("/") or redirect_to.startswith("//") or "\\" in redirect_to:
        redirect_to = "/items"
    if parsed.query:
        redirect_to = f"{redirect_to}?{parsed.query}"
    return RedirectResponse(redirect_to, status_code=302)
