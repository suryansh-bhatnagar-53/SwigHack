"""Three fictional demo users, so we can record the demo with three browser windows.

They are users of OUR app, not Swiggy accounts, so they work with mock, live and replay data
alike (Swiggy data comes from the one login in backend/.swiggy_tokens.json). Their phone
numbers start with 0000, which the normal login rejects, so nobody can OTP-log in as a demo
user by accident. Each has a home hostel (a spot id in campus.json) with a different gate time
(Arjun 9:00 PM, Riya 9:30 PM, Kabir 10:30 PM), so the squad deadline has someone to point at.
"""
from typing import Optional

from sqlmodel import Session, select

from .. import config
from ..models import User

# Demo logins work in these data modes and are refused in any other.
DEMO_LOGIN_MODES = ("mock", "live", "replay")

DEMO_USERS = [
    # Riya's hostel id stays "girls-hostel-a": renaming the hostel is one line in campus.json.
    {"key": "riya", "name": "Riya", "phone": "0000000001", "upi_id": "riya.demo@mockupi", "hostel": "girls-hostel-a"},
    {"key": "arjun", "name": "Arjun", "phone": "0000000002", "upi_id": "arjun.demo@mockupi", "hostel": "sai-hostel-boys"},
    {"key": "kabir", "name": "Kabir", "phone": "0000000003", "upi_id": "kabir.demo@mockupi", "hostel": "boys-hostel-b"},
]


def demo_logins_allowed() -> bool:
    return config.DATA_MODE in DEMO_LOGIN_MODES


def find_demo_user(key: str) -> Optional[dict]:
    return next((demo for demo in DEMO_USERS if demo["key"] == key), None)


def get_or_create_demo_user(session: Session, demo: dict) -> User:
    """The demo user's row; created the first time (e.g. after deleting squadsync.db)."""
    user = session.exec(select(User).where(User.phone == demo["phone"])).first()
    if user is None:
        user = User(name=demo["name"], phone=demo["phone"], upi_id=demo["upi_id"])
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


def seed_demo_users(session: Session) -> None:
    for demo in DEMO_USERS:
        get_or_create_demo_user(session, demo)
