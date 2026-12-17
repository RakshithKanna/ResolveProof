"""Exercise the real HTTP route with no database or target application."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.routers import assets
from helpdesk.routers.auth import get_current_user


@pytest.fixture
def app():
    instance = FastAPI()
    instance.include_router(assets.router)
    return instance


def test_resources_require_authentication(app):
    with TestClient(app) as client:
        assert client.get("/assets/1/resources").status_code == 401


@pytest.mark.parametrize("role", ["employee", "engineer", "admin"])
def test_resources_are_scoped_and_do_not_disclose_technical_details(app, monkeypatch, role):
    app.dependency_overrides[get_current_user] = lambda: {"role": role, "user_id": 7}
    lab = {"is_active": True, "base_url": APPROVED_BASE_URL}
    registered = {
        1: lab,
        2: {**lab, "is_active": False},
        3: {**lab, "base_url": "https://example.invalid"},
    }
    monkeypatch.setattr(assets.asset_repository, "get_asset", registered.get)
    with TestClient(app) as client:
        response = client.get("/assets/1/resources")
        assert response.status_code == 200
        rows = response.json()
        assert len(rows) == 4
        assert all(set(row) == {"resource_key", "display_name", "operations"} for row in rows)
        assert all(row["operations"] == ["READ"] for row in rows)
        assert client.get("/assets/2/resources").status_code == 404
        assert client.get("/assets/3/resources").json() == []
        assert client.get("/assets/4/resources").status_code == 404
        assert client.get("/assets/0/resources").status_code == 422
