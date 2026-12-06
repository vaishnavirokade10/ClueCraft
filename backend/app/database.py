from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings

Base = declarative_base()

_url = make_url(settings.DATABASE_URL)
_connect_args = {"check_same_thread": False} if _url.get_backend_name() == "sqlite" else {}
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_recycle=1800, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_database_exists():
    """Create the MySQL database if XAMPP is running but the DB is missing."""
    if _url.get_backend_name() != "mysql" or not _url.database:
        return
    server_engine = create_engine(_url.set(database=None))
    try:
        with server_engine.connect() as conn:
            conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{_url.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
            conn.commit()
    finally:
        server_engine.dispose()
