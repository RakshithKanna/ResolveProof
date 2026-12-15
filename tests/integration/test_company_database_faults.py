from dotenv import dotenv_values
from fastapi.testclient import TestClient

from company_lab.main import app
import company_lab.database as database
import company_lab.database_faults as fault_simulator

from company_lab.services.auth_service import (
    create_access_token
)

from company_lab.services.diagnostic_service import (
    get_diagnostic_key
)


client = TestClient(app)


def test_database_failure_and_recovery(monkeypatch):

    config = dict(dotenv_values(database.ENV_PATH))

    config["COMPANY_DB_FAULT_MODE"] = "healthy"

    # Change configuration in memory during testing
    monkeypatch.setattr(
        database,
        "dotenv_values",
        lambda path: config
    )

    connection = database.get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT user_id
            FROM lab_users
            WHERE username = 'priya'
            """
        )

        user = cursor.fetchone()

        assert user is not None

        user_id = user[0]

    finally:
        cursor.close()
        connection.close()

    auth_headers = {
        "Authorization":
            f"Bearer {create_access_token(user_id)}"
    }

    diagnostic_headers = {
        "X-Diagnostic-Key": get_diagnostic_key()
    }

    scenarios = [
        ("healthy", 200, True, []),
        ("broken", 503, None, None),
        ("insecure", 200, False, ["CREATE"]),
        ("healthy", 200, True, [])
    ]

    for mode, status, approved, unexpected in scenarios:

        config["COMPANY_DB_FAULT_MODE"] = mode

        health = client.get("/health")

        assert health.status_code == 200

        diagnostic = client.get(
            "/diagnostics/database",
            headers=diagnostic_headers
        )

        assert diagnostic.status_code == status

        resource = client.get(
            "/resources/employee_records",
            headers=auth_headers
        )

        assert resource.status_code == status

        if status == 200:
            data = diagnostic.json()

            assert data["connected"] is True
            assert data["query_successful"] is True

            assert data["database_name"] == "company_lab_db"

            assert data["approved_account"] is approved

            assert data["unexpected_schema_privileges"] == (
                unexpected
            )

            assert resource.json()["content"] == (
                "Sample employee records."
            )

        else:
            assert diagnostic.json() == {
                "detail": "Database diagnostic failed"
            }

            assert resource.json() == {
                "detail": "Application database unavailable"
            }


def test_fault_configuration_update(tmp_path, monkeypatch):

    env_file = tmp_path / ".env"

    env_file.write_text(
        "COMPANY_DB_FAULT_MODE=healthy\n"
        "OTHER_SETTING=unchanged\n",
        encoding="utf-8"
    )

    monkeypatch.setattr(
        fault_simulator,
        "ENV_PATH",
        env_file
    )

    for mode in ("broken", "insecure", "healthy"):

        fault_simulator.set_mode(mode)

        config = dotenv_values(env_file)

        assert config["COMPANY_DB_FAULT_MODE"] == mode

        assert config["OTHER_SETTING"] == "unchanged"