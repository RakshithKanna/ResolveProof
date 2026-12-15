from uuid import uuid4

from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection
from company_lab.security import hash_password

from company_lab.fault_simulator import (
    set_user_role
)

from company_lab.services.auth_service import (
    create_access_token
)

from company_lab.services.diagnostic_service import (
    get_diagnostic_key
)


client = TestClient(app)


def test_access_fault_and_recovery():

    username = f"test_{uuid4().hex}"

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # Create a temporary HR employee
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
                "Fault Simulation Test User",
                username,
                hash_password("TemporaryTestPassword@123")
            )
        )

        assert cursor.rowcount == 1

        user_id = cursor.lastrowid
        connection.commit()

        auth_headers = {
            "Authorization":
                f"Bearer {create_access_token(user_id)}"
        }

        diagnostic_headers = {
            "X-Diagnostic-Key": get_diagnostic_key()
        }

        scenarios = [
            ("HR", 200, 403),
            ("Employee", 403, 403),
            ("Admin", 200, 200),
            ("HR", 200, 403)
        ]

        for role, salary_status, settings_status in scenarios:

            set_user_role(username, role)

            salary = client.get(
                "/resources/salary_records",
                headers=auth_headers
            )

            settings = client.get(
                "/resources/system_settings",
                headers=auth_headers
            )

            diagnostics = client.get(
                f"/diagnostics/users/{user_id}/access",
                headers=diagnostic_headers
            )

            assert salary.status_code == salary_status
            assert settings.status_code == settings_status
            assert diagnostics.status_code == 200

            data = diagnostics.json()

            assert data["role"] == role

            access = {
                item["resource_key"]: item["access_allowed"]
                for item in data["resource_access"]
            }

            assert access["salary_records"] == (
                salary_status == 200
            )

            assert access["system_settings"] == (
                settings_status == 200
            )

    finally:
        connection.rollback()

        cursor.execute(
            "DELETE FROM lab_users WHERE username = %s",
            (username,)
        )

        connection.commit()
        cursor.close()
        connection.close()