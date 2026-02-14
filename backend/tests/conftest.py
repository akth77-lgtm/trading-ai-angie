import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    os.environ.setdefault("ANGIE_DATABASE_URL", "sqlite+pysqlite:///./test.db")
    os.environ.setdefault("ANGIE_MARKET_DATA_ENABLED", "false")

    from app.modules.database.connection import engine
    from app.modules.database.models import Base

    Base.metadata.create_all(engine)

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(engine)
