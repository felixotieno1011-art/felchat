from fastapi import Request

from app.core.config import settings


def get_client_ip(request: Request) -> str:
    """Client IP as seen by our own proxy, not as claimed by the client.

    Each proxy appends the address it received the request from, so the entry
    TRUSTED_PROXY_HOPS from the right is the one our trusted proxy recorded.
    Anything the client put further left is ignored.
    """
    hops = max(1, settings.TRUSTED_PROXY_HOPS)
    parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if len(parts) >= hops:
        return parts[-hops]
    return request.client.host if request.client else "unknown"
