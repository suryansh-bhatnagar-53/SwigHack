"""Database connection (one SQLite file, path set in config.py).

There are no migrations: tables are created at startup if they don't exist.
If you change a table in models.py, delete backend/squadsync.db and restart.
"""
from sqlmodel import Session, SQLModel, create_engine

from . import config

# check_same_thread=False: FastAPI may run a request on a different thread from the
# one that opened the SQLite connection. Safe here because each request gets its own Session.
engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})


def create_db_and_tables() -> None:
    from . import models  # noqa: F401  (importing models registers the tables with SQLModel)

    SQLModel.metadata.create_all(engine)


def get_session():
    """FastAPI dependency: one database session per request, closed afterwards."""
    with Session(engine) as session:
        yield session
