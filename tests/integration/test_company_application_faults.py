from uuid import uuid4

from fastapi.testclient import TestClient

from company_lab.main import app
from company_lab.database import get_connection

from company_lab.application_faults import (
    set_resource_content
)

from company_lab.services.auth_service import (
    create_access_token
)


client = TestClient(app)


def test_application_failure_and_recovery():
    resource_key = f"test_resource_{uuid4().hex}"

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # Retrieve existing fictional employees
        cursor.execute(
            """
            SELECT username, user_id
            FROM lab_users
            WHERE username IN ('priya', 'arun')
            """
        )

        users = dict(cursor.fetchall())

        assert "priya" in users
        assert "arun" in users

        # Create a temporary protected resource
        cursor.execute(
            """
            INSERT INTO lab_resources (
                resource_key,
                resource_name,
                resource_content,
                required_permission_id
            )
            SELECT %s, %s, %s, permission_id
            FROM lab_permissions
            WHERE permission_code = 'employees.read'
            """,
            (
                resource_key,
                "Temporary Test Resource",
                "Valid employee records"
            )
        )

        assert cursor.rowcount == 1

        connection.commit()

        authorized_headers = {
            "Authorization":
                f"Bearer {create_access_token(users['priya'])}"
        }

        prohibited_headers = {
            "Authorization":
                f"Bearer {create_access_token(users['arun'])}"
        }

        endpoint = f"/resources/{resource_key}"

        scenarios = [
            ("Valid employee records", 200),
            ("", 503),
            ("   ", 503),
            ("Valid employee records", 200)
        ]

        for content, expected_status in scenarios:

            set_resource_content(resource_key, content)

            # Application remains available
            health = client.get("/health")
            assert health.status_code == 200

            # Test actual resource functionality
            response = client.get(
                endpoint,
                headers=authorized_headers
            )

            assert response.status_code == expected_status

            if expected_status == 200:
                assert response.json()["content"] == content

            else:
                assert response.json() == {
                    "detail": "Resource content unavailable"
                }

            # Security must remain enforced
            prohibited = client.get(
                endpoint,
                headers=prohibited_headers
            )

            assert prohibited.status_code == 403

            unauthenticated = client.get(endpoint)

            assert unauthenticated.status_code == 401

    finally:
        connection.rollback()

        cursor.execute(
            """
            DELETE FROM lab_resources
            WHERE resource_key = %s
            """,
            (resource_key,)
        )

        connection.commit()
        cursor.close()
        connection.close()