from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection
from company_lab.security import hash_password
from company_lab.services.auth_service import create_access_token


client = TestClient(app)

TEST_PASSWORD = "TemporaryTestPassword@123"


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
            WHERE role_name = 'Employee'
            """,
            (
                "Temporary Test User",
                username,
                hash_password(TEST_PASSWORD)
            )
        )

        assert cursor.rowcount == 1

        user_id = cursor.lastrowid
        connection.commit()

        yield {
            "user_id": user_id,
            "username": username
        }

    finally:
        connection.rollback()

        cursor.execute(
            "DELETE FROM lab_users WHERE username = %s",
            (username,)
        )

        connection.commit()
        cursor.close()
        connection.close()


def login(username, password=TEST_PASSWORD):
    return client.post(
        "/auth/login",
        json={
            "username": username,
            "password": password
        }
    )


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def deactivate_user(user_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE lab_users
            SET is_active = FALSE
            WHERE user_id = %s
            """,
            (user_id,)
        )

        connection.commit()

    finally:
        cursor.close()
        connection.close()


def test_successful_login(test_user):
    response = login(test_user["username"])

    assert response.status_code == 200

    token = response.json()["access_token"]

    profile = client.get(
        "/auth/me",
        headers=auth_header(token)
    )

    assert profile.status_code == 200
    assert profile.json()["username"] == test_user["username"]
    assert profile.json()["role"] == "Employee"
    assert "password_hash" not in profile.json()


def test_wrong_password(test_user):
    response = login(
        test_user["username"],
        "WrongPassword"
    )

    assert response.status_code == 401


def test_unknown_user():
    response = login(f"missing_{uuid4().hex}")

    assert response.status_code == 401


def test_inactive_user(test_user):
    deactivate_user(test_user["user_id"])

    response = login(test_user["username"])

    assert response.status_code == 401


def test_missing_token():
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_invalid_token():
    response = client.get(
        "/auth/me",
        headers=auth_header("invalid-token")
    )

    assert response.status_code == 401


def test_expired_token(test_user):
    token = create_access_token(
        test_user["user_id"],
        lifetime=timedelta(seconds=-1)
    )

    response = client.get(
        "/auth/me",
        headers=auth_header(token)
    )

    assert response.status_code == 401


def test_deactivated_user_token(test_user):
    response = login(test_user["username"])

    assert response.status_code == 200

    token = response.json()["access_token"]

    deactivate_user(test_user["user_id"])

    profile = client.get(
        "/auth/me",
        headers=auth_header(token)
    )

    assert profile.status_code == 401