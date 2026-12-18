"""Three fictional demo users, so we can record the demo with three browser windows.

Mock mode only: the demo-login route refuses in live mode. Their phone numbers start with
0000, which the normal login rejects, so nobody can OTP-log in as a demo user by accident.
Each has a home hostel (a spot id in campus.json) with a different gate time, so their
deadlines differ and the squad deadline has someone to point at.
"""
from typing import Optional

from sqlmodel import Session, select

from ..models import User

DEMO_USERS = [
    {"key": "riya", "name": "Riya", "phone": "0000000001", "upi_id": "riya.demo@mockupi", "hostel": "girls-hostel-b"},
    {"key": "arjun", "name": "Arjun", "phone": "0000000002", "upi_id": "arjun.demo@mockupi", "hostel": "boys-hostel-a"},
    {"key": "kabir", "name": "Kabir", "phone": "0000000003", "upi_id": "kabir.demo@mockupi", "hostel": "boys-hostel-b"},
]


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
