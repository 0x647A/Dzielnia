import os

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

# Trust the X-Forwarded-For header ONLY when explicitly running behind a known
# reverse proxy. Otherwise a client could spoof the header (a fresh fake IP per
# request) to dodge the per-IP rate limit entirely.
_TRUST_PROXY = os.getenv("TRUST_PROXY", "false").lower() == "true"


def _client_ip(request: Request) -> str:
    if _TRUST_PROXY:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            # Left-most entry is the original client; the rest are proxy hops.
            return forwarded.split(",")[0].strip()
    return get_remote_address(request)


limiter = Limiter(key_func=_client_ip)
