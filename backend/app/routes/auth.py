"""Login routes (Phase 4). Owner: Person C.

Planned endpoints:
    POST /api/auth/request-otp   {name, phone} -> in mock mode the reply includes the hint "1234"
    POST /api/auth/verify-otp    {name, phone, otp} -> {token, user}
    GET  /api/me                 current user (needs "Authorization: Bearer <token>")
    PATCH /api/me                {upi_id}
    POST /api/auth/logout

TODO (live mode): login becomes Swiggy's own OAuth (phone + OTP on Swiggy's side).
"""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["auth"])
