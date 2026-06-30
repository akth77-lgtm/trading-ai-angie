import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    test_db_path = os.path.join(tempfile.gettempdir(), f"angie-test-{uuid.uuid4().hex}.db")
    if os.path.exists(test_db_path):
        os.remove(test_db_path)

    os.environ["ANGIE_DATABASE_URL"] = f"sqlite+pysqlite:///{test_db_path.replace(os.sep, '/')}"
    os.environ.setdefault("ANGIE_MARKET_DATA_ENABLED", "false")

    from app.modules.database.connection import engine
    from app.modules.database.models import Base

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(engine)
    engine.dispose()
    if os.path.exists(test_db_path):
        os.remove(test_db_path)
