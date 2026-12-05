
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app


# Use a separate database for testing
TEST_DATABASE_URL = make_url(
    settings.database_url
).set(database="notevault_test")

test_engine = create_engine(
    TEST_DATABASE_URL,
    pool_pre_ping=True
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create and clean up the test database tables."""

    # Safety check: never modify the development database
    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT DATABASE()")
        ).scalar()

        if database_name != "notevault_test":
            raise RuntimeError("Unsafe test database configuration")

    Base.metadata.create_all(bind=test_engine)

    yield

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def client(setup_test_database):
    """Provide a FastAPI client using the test database."""

    def override_get_db():
        db = TestingSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)

        # Reset test tables between test cases
        Base.metadata.drop_all(bind=test_engine)
        Base.metadata.create_all(bind=test_engine)


@pytest.fixture
def db_session(setup_test_database):
    """Provide direct access to the test database."""

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def auth_headers(client):
    """Register and authenticate the first test user."""

    response = client.post(
        "/auth/register",
        json={
            "email": "user1@example.com",
            "name": "Test User One",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        data={
            "username": "user1@example.com",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def second_user_headers(client):
    """Register and authenticate a second test user."""

    response = client.post(
        "/auth/register",
        json={
            "email": "user2@example.com",
            "name": "Test User Two",
            "password": "TestPassword456"
        }
    )

    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        data={
            "username": "user2@example.com",
            "password": "TestPassword456"
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}
