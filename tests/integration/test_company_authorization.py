from uuid import uuid4

import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection
from company_lab.security import hash_password

from company_lab.services.auth_service import (
    create_access_token
)

from company_lab.routers.permissions import (
    require_permission
)


client = TestClient(app)


# Test-only application for authorization checks
probe_app = FastAPI()


@probe_app.get("/salary")
def salary(
    user: dict = Depends(require_permission("salary.read"))
):
    return {"access": "granted"}


@probe_app.get("/settings")
def settings(
    user: dict = Depends(require_permission("settings.read"))
):
    return {"access": "granted"}


probe_client = TestClient(probe_app)


@pytest.fixture
def test_user():
    username = f"test_{uuid4().hex}"

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO lab_users (
                full_name, username, password_hash, role_id
            )
            SELECT %s, %s, %s, role_id
            FROM lab_roles
            WHERE role_name = 'HR'
            """,
            (
                "Authorization Test User",
                username,
                hash_password("TemporaryTestPassword@123")
            )
        )

        assert cursor.rowcount == 1

        user_id = cursor.lastrowid
        connection.commit()

        yield user_id

    finally:
        connection.rollback()

        cursor.execute(
            "DELETE FROM lab_users WHERE username = %s",
            (username,)
        )

        connection.commit()
        cursor.close()
        connection.close()


def auth_header(user_id):
    token = create_access_token(user_id)

    return {
        "Authorization": f"Bearer {token}"
    }


def change_role(user_id, role_name):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE lab_users
            SET role_id = (
                SELECT role_id
                FROM lab_roles
                WHERE role_name = %s
            )
            WHERE user_id = %s
            """,
            (role_name, user_id)
        )

        connection.commit()

    finally:
        cursor.close()
        connection.close()


def test_hr_permissions(test_user):
    response = client.get(
        "/permissions/me",
        headers=auth_header(test_user)
    )

    assert response.status_code == 200

    assert set(response.json()["permissions"]) == {
        "notices.read",
        "employees.read",
        "salary.read"
    }


def test_permissions_without_token():
    response = client.get("/permissions/me")

    assert response.status_code == 401


def test_authorized_access(test_user):
    response = probe_client.get(
        "/salary",
        headers=auth_header(test_user)
    )

    assert response.status_code == 200


def test_prohibited_access(test_user):
    response = probe_client.get(
        "/settings",
        headers=auth_header(test_user)
    )

    assert response.status_code == 403


def test_protected_endpoint_without_token():
    response = probe_client.get("/salary")

    assert response.status_code == 401


def test_role_change_with_existing_token(test_user):
    headers = auth_header(test_user)

    response = probe_client.get(
        "/salary",
        headers=headers
    )

    assert response.status_code == 200

    change_role(test_user, "Employee")

    response = probe_client.get(
        "/salary",
        headers=headers
    )

    assert response.status_code == 403

    permissions = client.get(
        "/permissions/me",
        headers=headers
    )

    assert permissions.status_code == 200

    assert permissions.json()["permissions"] == [
        "notices.read"
    ]


def test_admin_permissions(test_user):
    change_role(test_user, "Admin")

    headers = auth_header(test_user)

    response = client.get(
        "/permissions/me",
        headers=headers
    )

    assert response.status_code == 200

    assert set(response.json()["permissions"]) == {
        "notices.read",
        "employees.read",
        "salary.read",
        "settings.read"
    }

    response = probe_client.get(
        "/settings",
        headers=headers
    )

    assert response.status_code == 200