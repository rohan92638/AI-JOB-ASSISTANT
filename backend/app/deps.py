"""Shared FastAPI dependencies."""
from fastapi import HTTPException, Request

from app.services.rate_limit import client_ip


def rate_limited(request: Request) -> None:
    """Reject the request with 429 if this IP made too many requests this minute."""
    limiter = request.app.state.limiter
    ip = client_ip(dict(request.headers), request.client.host if request.client else None)
    key = f"{ip}:{request.url.path}"
    if not limiter.allow(key):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a minute and try again.",
            headers={"Retry-After": str(limiter.retry_after(key))},
        )
