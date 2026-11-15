import os

# Must be set before the app is imported: no Redis, no Celery during tests.
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
os.environ["QUEUE_TASKS"] = "false"
os.environ.setdefault("WEBHOOK_SECRET", "test-webhook")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.session import Base, get_db
from app.main import app as fastapi_app
import app.models as _models  # noqa: F401

TABLES = "businesses, users, services, working_hours, bookings, payments, webhook_events"


@pytest.fixture(scope="session")
def engine():
    base_url = make_url(settings.database_url)
    test_db = f"{base_url.database}_test"
    admin = create_engine(base_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": test_db}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{test_db}"'))
    admin.dispose()

    eng = create_engine(base_url.set(database=test_db), pool_size=30, max_overflow=10)
    with eng.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def SessionTest(engine):
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def client(SessionTest):
    def override_get_db():
        db = SessionTest()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()
