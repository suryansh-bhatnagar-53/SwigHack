"""Login routes (Phase 4). Owner: Person C.

    POST  /api/auth/request-otp   {name, phone}       -> "OTP sent" (+ the prototype hint: 1234)
    POST  /api/auth/verify-otp    {name, phone, otp}  -> {token, user}
    GET   /api/auth/demo-users                        -> the 3 demo users ([] if demo logins are off)
    POST  /api/auth/demo-login    {key}               -> {token, user}  (mock, live and replay modes)
    GET   /api/me   ·   PATCH /api/me {name?, upi_id?}   ·   POST /api/auth/logout

Every route that needs a user uses Depends(get_current_user), which reads the
"Authorization: Bearer <token>" header that frontend/src/api/client.js adds.
No SMS is ever sent: the OTP is always MOCK_OTP from .env.

Live mode (Phase 6.5) keeps this login: our users are not Swiggy accounts. Swiggy data comes
from the one Swiggy login in backend/.swiggy_tokens.json (scripts/swiggy_login.py).
"""
import re
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header
from sqlmodel import Session, select

from .. import config
from ..db import get_session
from ..models import AuthToken, User
from ..schemas import DemoLogin, DemoUserOut, LoginResult, OtpRequest, OtpVerify, ProfileUpdate, UserOut
from ..services import campus, clock
from ..services.demo_users import DEMO_USERS, demo_logins_allowed, find_demo_user, get_or_create_demo_user
from ..services.errors import api_error

router = APIRouter(prefix="/api", tags=["auth"])

PHONE_PATTERN = re.compile(r"^[6-9]\d{9}$")  # Indian mobile numbers: 10 digits starting 6-9
# A UPI ID looks like name@bank. We only check the SHAPE: the app never sends money (Phase 5).
UPI_PATTERN = re.compile(r"^[a-zA-Z0-9._-]{2,64}@[a-zA-Z][a-zA-Z0-9]{1,63}$")


def optional_user(authorization: Optional[str] = Header(None), session: Session = Depends(get_session)) -> Optional[User]:
    """FastAPI dependency: the logged-in user, or None (for pages that also work logged out)."""
    token = authorization.removeprefix("Bearer ").strip() if authorization else ""
    row = session.get(AuthToken, token) if token else None
    return session.get(User, row.user_id) if row else None


def get_current_user(user: Optional[User] = Depends(optional_user)) -> User:
    """FastAPI dependency: the logged-in user, or a 401 the frontend turns into "please log in"."""
    if user is None:
        raise api_error(401, "not_logged_in", "Please log in first.")
    return user


def issue_token(session: Session, user: User) -> LoginResult:
    token = secrets.token_urlsafe(24)  # long and random, so it can't be guessed
    session.add(AuthToken(token=token, user_id=user.id))
    session.commit()
    session.refresh(user)  # commit() empties the object; reload it before copying its fields
    return LoginResult(token=token, user=UserOut.model_validate(user, from_attributes=True))


def check_phone(phone: str) -> str:
    phone = phone.strip()
    if not PHONE_PATTERN.match(phone):
        raise api_error(422, "bad_phone", "Enter a 10-digit mobile number (starting with 6, 7, 8 or 9).")
    return phone


@router.post("/auth/request-otp")
def request_otp(body: OtpRequest):
    check_phone(body.phone)
    return {"message": "OTP sent", "hint": f"Prototype: no SMS is sent. The OTP is {config.MOCK_OTP}."}


@router.post("/auth/verify-otp", response_model=LoginResult)
def verify_otp(body: OtpVerify, session: Session = Depends(get_session)):
    phone = check_phone(body.phone)
    if body.otp.strip() != config.MOCK_OTP:
        raise api_error(401, "wrong_otp", "That OTP isn't right. Try again.")
    user = session.exec(select(User).where(User.phone == phone)).first()
    if user is None:  # first login = sign-up
        user = User(name=body.name.strip(), phone=phone)
        session.add(user)
        session.commit()
        session.refresh(user)
    return issue_token(session, user)


@router.get("/auth/demo-users", response_model=list[DemoUserOut])
def demo_users():
    """The buttons on the login page. Empty when demo logins are off, so the buttons disappear."""
    if not demo_logins_allowed():
        return []
    result = []
    for demo in DEMO_USERS:
        spot = campus.find_spot(demo["hostel"])
        label = f"{spot.name} · gate {clock.format_hhmm(spot.gate_closes)}" if spot and spot.gate_closes else ""
        result.append(
            DemoUserOut(key=demo["key"], name=demo["name"], hostel_spot_id=spot.id if spot else None, hostel_label=label)
        )
    return result


@router.post("/auth/demo-login", response_model=LoginResult)
def demo_login(body: DemoLogin, session: Session = Depends(get_session)):
    if not demo_logins_allowed():
        raise api_error(403, "demo_login_off", "Demo login is off in this data mode.")
    demo = find_demo_user(body.key)
    if demo is None:
        raise api_error(404, "unknown_demo_user", "There's no demo user with that name.")
    return issue_token(session, get_or_create_demo_user(session, demo))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    if body.name is not None:
        user.name = body.name.strip()
    if body.upi_id is not None:
        upi_id = body.upi_id.strip()
        if upi_id and not UPI_PATTERN.match(upi_id):
            raise api_error(422, "bad_upi", "A UPI ID looks like name@bank (for example riya@okaxis).")
        user.upi_id = upi_id or None  # an empty box clears it
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post("/auth/logout")
def logout(authorization: Optional[str] = Header(None), session: Session = Depends(get_session)):
    """Forget this browser's token. Logging out twice is fine."""
    token = authorization.removeprefix("Bearer ").strip() if authorization else ""
    row = session.get(AuthToken, token) if token else None
    if row:
        session.delete(row)
        session.commit()
    return {"logged_out": True}
