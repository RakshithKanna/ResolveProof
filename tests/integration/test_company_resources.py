from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection
from company_lab.security import hash_password

from company_lab.services.auth_service import (
    create_access_token
)


client = TestClient(app)


EXPECTED_CONTENT = {
    "company_notices": "Welcome to the company portal.",
    "employee_records": "Sample employee records.",
    "salary_records": "Sample salary information.",
    "system_settings": "Sample internal system configuration."
}


@pytest.fixture
def make_user():
    connection = get_connection()
    cursor = connection.cursor()

    created_users = []

    def create_user(role):
        username = f"test_{uuid4().hex}"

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
            WHERE role_name = %s
            """,
            (
                "Resource Test User",
                username,
                hash_password("TemporaryTestPassword@123"),
                role
            )
        )

        assert cursor.rowcount == 1

        user_id = cursor.lastrowid
        created_users.append(user_id)

        connection.commit()

        return user_id

    try:
        yield create_user

    finally:
        connection.rollback()

        for user_id in created_users:
            cursor.execute(
                "DELETE FROM lab_users WHERE user_id = %s",
                (user_id,)
            )

        connection.commit()
        cursor.close()
        connection.close()


def auth_header(user_id):
    token = create_access_token(user_id)

    return {
        "Authorization": f"Bearer {token}"
    }


@pytest.mark.parametrize(
    "role,resource_key,expected_status",
    [
        ("Employee", "company_notices", 200),
        ("Employee", "employee_records", 403),
        ("Employee", "salary_records", 403),
        ("Employee", "system_settings", 403),

        ("HR", "company_notices", 200),
        ("HR", "employee_records", 200),
        ("HR", "salary_records", 200),
        ("HR", "system_settings", 403),

        ("Admin", "company_notices", 200),
        ("Admin", "employee_records", 200),
        ("Admin", "salary_records", 200),
        ("Admin", "system_settings", 200)
    ]
)
def test_resource_access(
    make_user,
    role,
    resource_key,
    expected_status
):
    user_id = make_user(role)

    response = client.get(
        f"/resources/{resource_key}",
        headers=auth_header(user_id)
    )

    assert response.status_code == expected_status

    if expected_status == 200:
        assert response.json()["resource_key"] == resource_key

        assert response.json()["content"] == (
            EXPECTED_CONTENT[resource_key]
        )

        assert response.headers["cache-control"] == "no-store"

    else:
        assert response.json() == {
            "detail": "Insufficient permissions"
        }


def test_resource_without_token():
    response = client.get(
        "/resources/salary_records"
    )

    assert response.status_code == 401


def test_nonexistent_resource(make_user):
    user_id = make_user("Admin")

    response = client.get(
        "/resources/unknown_resource",
        headers=auth_header(user_id)
    )

    assert response.status_code == 404


def test_resource_access_after_role_change(make_user):
    user_id = make_user("HR")
    headers = auth_header(user_id)

    # Before role change
    response = client.get(
        "/resources/salary_records",
        headers=headers
    )

    assert response.status_code == 200

    # Change the employee's role in MySQL
    connection = get_connection()
    cursor = connection.cursor()

    try:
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
            (user_id,)
        )

        connection.commit()

    finally:
        cursor.close()
        connection.close()

    # Test again using the same authentication token
    response = client.get(
        "/resources/salary_records",
        headers=headers
    )

    assert response.status_code == 403

    # Ensure authorized access still works
    response = client.get(
        "/resources/company_notices",
        headers=headers
    )

    assert response.status_code == 200