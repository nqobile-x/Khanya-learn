"""Every test gets its own empty database. Set KHANYA_TEST_DATABASE_URL to run them on PostgreSQL instead of SQLite."""

import itertools
import os

os.environ.update(LOCAL_LLM="off", TUTOR_CACHE="off", KHANYA_ENV="production", KHANYA_HOSTS="testserver")
os.environ.pop("GROQ_API_KEY", None)

import pytest
from fastapi.testclient import TestClient

from khanya import db as database
from khanya import security
from khanya.models import Base

PASSWORD = "maize tractor violin"
_numbers = itertools.count(1)


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    monkeypatch.setenv("KHANYA_DATABASE_URL", os.getenv("KHANYA_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}")
    database.reset()
    Base.metadata.drop_all(database.engine())
    Base.metadata.create_all(database.engine())
    for limiter in security.LIMITS.values():
        limiter._hits.clear()
    yield
    database.reset()


@pytest.fixture
def db():
    with database.new_session() as session:
        yield session


@pytest.fixture
def visitor():
    """Makes separate browsers, each with its own cookies, that send what a real browser sends."""
    from khanya.app import create_app

    app = create_app()

    def make() -> TestClient:
        return TestClient(app, base_url="https://testserver", headers={"Sec-Fetch-Site": "same-origin"}, follow_redirects=False)

    return make


@pytest.fixture
def person(visitor, db):
    """A signed-in learner or facilitator. `person().user_id` and `.username` say who."""
    from khanya.accounts import create_user

    def make(role: str = "learner", tracks: tuple[str, ...] = ()) -> TestClient:
        name = f"tester{next(_numbers)}"
        user, code = create_user(db, name, name.title(), PASSWORD, role)
        db.commit()
        client = visitor()
        assert client.post("/signin", data={"username": name, "password": PASSWORD}).status_code == 303
        for track in tracks:
            client.post(f"/courses/{track}/start")
        client.user_id, client.username, client.recovery_code = user.id, name, code
        return client

    return make
