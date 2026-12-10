from __future__ import annotations

import os

os.environ["ENV"] = "test"
os.environ["AUTH_MODE"] = "dev"
os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from fastapi.testclient import TestClient

from app.db import Base, init_engine
from app.main import app
from app.storage import MemoryStore, get_store

H = {"X-Requested-With": "studio"}


@pytest.fixture()
def client():
    engine = init_engine("sqlite://")
    Base.metadata.create_all(engine)
    store = MemoryStore()
    app.dependency_overrides[get_store] = lambda: store
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def login(c: TestClient, email: str, roles: list[str], name: str = "Persona de prueba") -> dict:
    r = c.post("/api/auth/dev-login", json={"email": email, "name": name, "roles": roles}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()
