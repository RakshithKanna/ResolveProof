from datetime import timedelta
from uuid import uuid4

import pytest

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from helpdesk.main import app
from helpdesk.core.security import hash_password

from helpdesk.repositories.user_repository import (
    find_login_user,
    get_active_user
)

from helpdesk.services.auth_service import (
    create_access_token
)

from helpdesk.routers.auth import require_roles

from company_lab.services.auth_service import (
    create_access_token as create_company_token
)


client = TestClient(app)

TEST_PASSWORD = "TemporaryTestPassword@123"


# Test-only endpoints for checking role restrictions

probe_app = FastAPI()


@probe_app.get("/employee")
def employee_probe(
    user: dict = Depends(require_roles("employee"))
):
    return {"access": "granted"}


@probe_app.get("/engineer")
def engineer_probe(
    user: dict = Depends(require_roles("engineer"))
):
    return {"access": "granted"}


@probe_app.get("/admin")
def admin_probe(
    user: dict = Depends(require_roles("admin"))
):
    return {"access": "granted"}


probe_client = TestClient(probe_app)


def get_user_id(username):
    user = find_login_user(username)

    assert user is not None

    return user["user_id"]


def auth_header(username):
    token = create_access_token(
        get_user_id(username)
    )

    return {
        "Authorization": f"Bearer {token}"
    }


def login(username, password):
    return client.post(
        "/auth/login",
        json={
            "username": username,
            "password": password
        }
    )


@pytest.mark.parametrize(
    "username,role",
    [
        ("priya", "employee"),
        ("meera", "engineer"),
        ("helpdesk_admin", "admin")
    ]
)
def test_profile_by_role(username, role):

    response = client.get(
        "/auth/me",
        headers=auth_header(username)
    )

    assert response.status_code == 200

    data = response.json()

    assert data["username"] == username
    assert data["role"] == role
    assert "password_hash" not in data


@pytest.mark.parametrize(
    "username,endpoint,expected",
    [
        ("priya", "/employee", 200),
        ("priya", "/engineer", 403),
        ("priya", "/admin", 403),

        ("meera", "/employee", 403),
        ("meera", "/engineer", 200),
        ("meera", "/admin", 403),

        ("helpdesk_admin", "/employee", 403),
        ("helpdesk_admin", "/engineer", 403),
        ("helpdesk_admin", "/admin", 200)
    ]
)
def test_role_restrictions(
    username,
    endpoint,
    expected
):
    response = probe_client.get(
        endpoint,
        headers=auth_header(username)
    )

    assert response.status_code == expected


def test_successful_login(monkeypatch):

    user = dict(find_login_user("priya"))

    user["password_hash"] = hash_password(
        TEST_PASSWORD
    )

    monkeypatch.setattr(
        "helpdesk.services.auth_service.find_login_user",
        lambda username: user
    )

    response = login("priya", TEST_PASSWORD)

    assert response.status_code == 200

    token = response.json()["access_token"]

    profile = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert profile.status_code == 200
    assert profile.json()["username"] == "priya"


def test_wrong_password():

    response = login(
        "priya",
        uuid4().hex
    )

    assert response.status_code == 401


def test_unknown_username():

    response = login(
        f"missing_{uuid4().hex}",
        TEST_PASSWORD
    )

    assert response.status_code == 401


def test_inactive_login(monkeypatch):

    user = dict(find_login_user("priya"))

    user["password_hash"] = hash_password(
        TEST_PASSWORD
    )

    user["is_active"] = False

    monkeypatch.setattr(
        "helpdesk.services.auth_service.find_login_user",
        lambda username: user
    )

    response = login("priya", TEST_PASSWORD)

    assert response.status_code == 401


def test_missing_token():

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_invalid_token():

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401


def test_expired_token():

    token = create_access_token(
        get_user_id("priya"),
        lifetime=timedelta(seconds=-1)
    )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_company_lab_token_rejected():

    # Generate a token signed by Company Lab
    token = create_company_token(
        get_user_id("priya")
    )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_inactive_user_token(monkeypatch):

    headers = auth_header("priya")

    monkeypatch.setattr(
        "helpdesk.routers.auth.get_active_user",
        lambda user_id: None
    )

    response = client.get(
        "/auth/me",
        headers=headers
    )

    assert response.status_code == 401


def test_current_role_used(monkeypatch):

    headers = auth_header("meera")

    response = probe_client.get(
        "/engineer",
        headers=headers
    )

    assert response.status_code == 200

    user = get_active_user(
        get_user_id("meera")
    )

    changed_user = {
        **user,
        "role": "employee"
    }

    # Simulate a role change in the repository result
    monkeypatch.setattr(
        "helpdesk.routers.auth.get_active_user",
        lambda user_id: changed_user
    )

    # The same token must no longer allow engineer access
    response = probe_client.get(
        "/engineer",
        headers=headers
    )

    assert response.status_code == 403

    response = probe_client.get(
        "/employee",
        headers=headers
    )

    assert response.status_code == 200