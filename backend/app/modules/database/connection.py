from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()

if not settings.database_url:
    raise ValueError("database_url is required")


def _resolve_database_url(raw_url: str) -> str:
    # Keep :memory: and absolute URLs unchanged.
    if not raw_url.startswith("sqlite"):
        return raw_url
    if raw_url in {"sqlite://", "sqlite:///:memory:", "sqlite+pysqlite:///:memory:"}:
        return raw_url

    prefixes = ("sqlite:///./", "sqlite+pysqlite:///./")
    for prefix in prefixes:
        if raw_url.startswith(prefix):
            relative_path = raw_url[len(prefix):]
            backend_root = Path(__file__).resolve().parents[3]
            absolute_db_path = (backend_root / relative_path).resolve()
            return f"{prefix[:prefix.index('///') + 3]}{absolute_db_path.as_posix()}"
    return raw_url


resolved_database_url = _resolve_database_url(settings.database_url)

engine_kwargs: dict = {"pool_pre_ping": True}
if resolved_database_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}

engine = create_engine(resolved_database_url, **engine_kwargs)

if resolved_database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def initialize_database() -> None:
    # Ensure required tables exist for local runs where migrations were not applied yet.
    from app.modules.database.models import Base

    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
