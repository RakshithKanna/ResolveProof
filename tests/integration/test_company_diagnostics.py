from uuid import uuid4

import pytest
import mysql.connector

from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection
from company_lab.security import hash_password

from company_lab.services.auth_service import (
    create_access_token
)

from company_lab.services.diagnostic_service import (
    get_diagnostic_key
)


client = TestClient(app)


def diagnostic_headers():
    return {
        "X-Diagnostic-Key": get_diagnostic_key()
    }


@pytest.fixture
def test_user():
    username = f"test_{uuid4().hex}"

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO lab_users (
                full_name,
                username,
                password_hash,
                role_id
            )
            SELECT %s, %s, %s, role_id
            FROM lab_roles
            WHERE role_name = 'HR'
            """,
            (
                "Diagnostic Test User",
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


@pytest.mark.parametrize(
    "endpoint",
    [
        "/diagnostics/health",
        "/diagnostics/users/1/access",
        "/diagnostics/database"
    ]
)
def test_missing_api_key(endpoint):
    response = client.get(endpoint)

    assert response.status_code == 401


def test_invalid_api_key():
    response = client.get(
        "/diagnostics/health",
        headers={"X-Diagnostic-Key": "invalid-key"}
    )

    assert response.status_code == 401


def test_employee_token_not_sufficient(test_user):
    token = create_access_token(test_user)

    response = client.get(
        "/diagnostics/health",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_authorized_diagnostic_health():
    response = client.get(
        "/diagnostics/health",
        headers=diagnostic_headers()
    )

    assert response.status_code == 200
    assert response.json()["status"] == "available"


def test_user_access_snapshot(test_user):
    response = client.get(
        f"/diagnostics/users/{test_user}/access",
        headers=diagnostic_headers()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["role"] == "HR"
    assert data["is_active"] is True

    assert set(data["effective_permissions"]) == {
        "notices.read",
        "employees.read",
        "salary.read"
    }

    access = {
        item["resource_key"]: item["access_allowed"]
        for item in data["resource_access"]
    }

    assert access["salary_records"] is True
    assert access["system_settings"] is False

    assert "password_hash" not in data

    for resource in data["resource_access"]:
        assert "content" not in resource
        assert "resource_content" not in resource


def test_unknown_employee():
    response = client.get(
        "/diagnostics/users/2147483647/access",
        headers=diagnostic_headers()
    )

    assert response.status_code == 404


def test_database_diagnostics():
    response = client.get(
        "/diagnostics/database",
        headers=diagnostic_headers()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["connected"] is True
    assert data["query_successful"] is True
    assert data["database_name"] == "company_lab_db"

    assert data["database_account"].split("@")[0] == (
        "company_lab_app"
    )

    assert data["employee_count"] >= 3


def test_database_failure(monkeypatch):

    def unavailable_connection():
        raise mysql.connector.Error(
            "Simulated database connection failure"
        )

    monkeypatch.setattr(
        "company_lab.services.diagnostic_service.get_connection",
        unavailable_connection
    )

    response = client.get(
        "/diagnostics/database",
        headers=diagnostic_headers()
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Database diagnostic failed"
    }


def test_diagnostic_permission_changes(test_user):
    connection = get_connection()
    cursor = connection.cursor()

    endpoint = f"/diagnostics/users/{test_user}/access"

    try:
        # Change the temporary employee's role
        cursor.execute(
            """
            UPDATE lab_users
            SET role_id = (
                SELECT role_id
                FROM lab_roles
                WHERE role_name = 'Employee'
            )
            WHERE user_id = %s
            """,
            (test_user,)
        )

        connection.commit()

        response = client.get(
            endpoint,
            headers=diagnostic_headers()
        )

        assert response.status_code == 200

        data = response.json()

        assert data["role"] == "Employee"

        assert data["effective_permissions"] == [
            "notices.read"
        ]

        # Deactivate the temporary account
        cursor.execute(
            """
            UPDATE lab_users
            SET is_active = FALSE
            WHERE user_id = %s
            """,
            (test_user,)
        )

        connection.commit()

        response = client.get(
            endpoint,
            headers=diagnostic_headers()
        )

        assert response.status_code == 200

        data = response.json()

        assert data["is_active"] is False
        assert data["effective_permissions"] == []

        assert all(
            not resource["access_allowed"]
            for resource in data["resource_access"]
        )

    finally:
        cursor.close()
        connection.close()