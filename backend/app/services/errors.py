"""One way to report errors the user can act on.

Every app error has a `code` (the frontend can react to it, e.g. "already_in_cart" opens the
"Discard it and join?" dialog) and a `message` (plain words we can show as-is). FastAPI sends
them as {"detail": {"code": ..., "message": ..., ...extra}}.

Status codes we use: 401 not logged in · 403 not allowed (not the host, not your item) ·
404 not found · 409 not now (cart locked, already in a cart) · 422 bad input.
"""
from fastapi import HTTPException


def api_error(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})
