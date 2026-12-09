from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.control_database_url.startswith("sqlite") else {}
engine = create_engine(settings.control_database_url, connect_args=connect_args, pool_pre_ping=True)
if settings.control_database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _pragma(dbapi_connection, _record):  # pragma: no cover
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Path(settings.control_data_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)