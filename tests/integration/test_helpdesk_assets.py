import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories import asset_repository

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)


ASSET_PAYLOAD = {
    "asset_name": "Company Lab",
    "base_url": "http://127.0.0.1:8001",
    "description": "Local company application"
}


def auth_headers(username):

    user = find_login_user(username)

    assert user is not None

    token = create_access_token(
        user["user_id"]
    )

    return {
        "Authorization": f"Bearer {token}"
    }


def registered_asset():

    response = client.get(
        "/assets",
        headers=auth_headers("helpdesk_admin")
    )

    assert response.status_code == 200

    return next(
        asset
        for asset in response.json()
        if asset["asset_name"] == "Company Lab"
    )


@pytest.mark.parametrize(
    "username",
    [
        "priya",
        "meera",
        "helpdesk_admin"
    ]
)
def test_list_assets(username):

    response = client.get(
        "/assets",
        headers=auth_headers(username)
    )

    assert response.status_code == 200

    assets = response.json()

    assert any(
        asset["asset_name"] == "Company Lab"
        and asset["base_url"] == "http://127.0.0.1:8001"
        and asset["is_active"] is True
        for asset in assets
    )


def test_get_asset():

    asset = registered_asset()

    response = client.get(
        f"/assets/{asset['asset_id']}",
        headers=auth_headers("priya")
    )

    assert response.status_code == 200
    assert response.json() == asset


def test_nonexistent_asset():

    response = client.get(
        "/assets/2147483647",
        headers=auth_headers("helpdesk_admin")
    )

    assert response.status_code == 404


def test_duplicate_asset():

    response = client.post(
        "/assets",
        json=ASSET_PAYLOAD,
        headers=auth_headers("helpdesk_admin")
    )

    assert response.status_code == 409


def test_admin_registration(monkeypatch):

    def simulated_create(
        asset_name,
        base_url,
        description
    ):
        return {
            "asset_id": 999,
            "asset_name": asset_name,
            "base_url": base_url,
            "description": description,
            "is_active": True
        }

    monkeypatch.setattr(
        asset_repository,
        "create_asset",
        simulated_create
    )

    response = client.post(
        "/assets",
        json=ASSET_PAYLOAD,
        headers=auth_headers("helpdesk_admin")
    )

    assert response.status_code == 201
    assert response.json()["asset_name"] == "Company Lab"
    assert response.json()["is_active"] is True


@pytest.mark.parametrize(
    "username",
    ["priya", "meera"]
)
def test_registration_forbidden(username):

    response = client.post(
        "/assets",
        json=ASSET_PAYLOAD,
        headers=auth_headers(username)
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "method",
    ["GET", "POST"]
)
def test_missing_authentication(method):

    if method == "POST":
        response = client.post(
            "/assets",
            json=ASSET_PAYLOAD
        )

    else:
        response = client.get("/assets")

    assert response.status_code == 401


@pytest.mark.parametrize(
    "invalid_url",
    [
        "https://example.com",
        "http://127.0.0.1:8000",
        "http://localhost:8001",
        "file:///etc/passwd",
        "http://127.0.0.1:8001/diagnostics"
    ]
)
def test_unapproved_urls(invalid_url):

    payload = {
        **ASSET_PAYLOAD,
        "base_url": invalid_url
    }

    response = client.post(
        "/assets",
        json=payload,
        headers=auth_headers("helpdesk_admin")
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "username,expected_status",
    [
        ("priya", 404),
        ("helpdesk_admin", 200)
    ]
)
def test_inactive_asset_visibility(
    monkeypatch,
    username,
    expected_status
):

    inactive_asset = {
        "asset_id": 999,
        **ASSET_PAYLOAD,
        "is_active": False
    }

    monkeypatch.setattr(
        asset_repository,
        "get_asset",
        lambda asset_id: inactive_asset
    )

    response = client.get(
        "/assets/999",
        headers=auth_headers(username)
    )

    assert response.status_code == expected_status