import httpx
import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.core.database import get_connection

from helpdesk.engines import diagnostic_engine

from helpdesk.repositories import diagnostic_repository

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)


def user_id(username):

    user = find_login_user(username)
    assert user is not None

    return user["user_id"]


def headers(username):

    token = create_access_token(user_id(username))

    return {
        "Authorization": f"Bearer {token}"
    }


class RollbackConnection:

    def __init__(self, connection):

        self.connection = connection

    def __getattr__(self, name):

        return getattr(self.connection, name)

    def commit(self):

        pass

    def rollback(self):
        with self.connection.cursor() as cursor:
            cursor.execute("ROLLBACK TO SAVEPOINT before_diagnostics")

    def close(self):

        pass


@pytest.fixture
def make_ticket(monkeypatch, scoped_employee):

    connection = get_connection()
    connection.autocommit = False

    wrapper = RollbackConnection(connection)

    monkeypatch.setattr(
        diagnostic_repository,
        "get_connection",
        lambda: wrapper
    )

    def create(category_code):

        cursor = connection.cursor(
            dictionary=True
        )

        try:

            cursor.execute(
                """
                SELECT category_id
                FROM incident_categories
                WHERE category_code = %s
                """,
                (category_code,)
            )

            category_id = (
                cursor.fetchone()["category_id"]
            )

            cursor.execute(
                """
                SELECT asset_id
                FROM assets
                WHERE asset_name = 'Company Lab'
                """
            )

            asset_id = (
                cursor.fetchone()["asset_id"]
            )

            cursor.execute(
                """
                SELECT contract_version_id
                FROM resolution_contracts
                WHERE category_id = %s
                    AND asset_id = %s
                ORDER BY version_number DESC
                LIMIT 1
                """,
                (category_id, asset_id)
            )

            contract_id = cursor.fetchone()[
                "contract_version_id"
            ]

            cursor.execute(
                """
                INSERT INTO tickets (
                    title,
                    description,
                    reported_by,
                    asset_id,
                    assigned_engineer_id,
                    suggested_category_id,
                    provisional_contract_version_id,
                    status,
                    ticket_parameters
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, 'ASSIGNED', %s
                )
                """,
                (
                    "Temporary diagnostic test",
                    "Temporary incident",
                    user_id("priya"),
                    asset_id,
                    user_id("meera"),
                    category_id,
                    contract_id,
                    "{}"
                )
            )

            ticket_id = cursor.lastrowid
            scoped_employee(connection, ticket_id)
            cursor.execute("SAVEPOINT before_diagnostics")
            return ticket_id

        finally:
            cursor.close()

    try:

        yield create

    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def mock_http(monkeypatch):

    original_factory = diagnostic_engine.make_client

    key = diagnostic_engine.get_diagnostic_key()

    calls = []

    def install(mode=None):

        def handler(request):

            path = request.url.path

            calls.append(path)

            assert request.url.host == "127.0.0.1"
            assert request.url.port == 8001
            assert request.method == "GET"

            if path == "/health":

                assert "X-Diagnostic-Key" not in (
                    request.headers
                )

                return httpx.Response(
                    200,
                    json={
                        "service": "company_lab",
                        "status": "healthy"
                    }
                )

            assert request.headers.get(
                "X-Diagnostic-Key"
            ) == key

            if path == "/diagnostics/health":

                return httpx.Response(
                    200,
                    json={
                        "service": "company_lab_diagnostics",
                        "status": "available"
                    }
                )

            if path == "/diagnostics/database":

                if mode == "unavailable":

                    return httpx.Response(503)

                if mode == "connection_error":

                    raise httpx.ConnectError(
                        "Simulated connection failure",
                        request=request
                    )

                if mode == "invalid_response":

                    return httpx.Response(
                        200,
                        json={"message": "Invalid evidence"}
                    )

                if mode == "redirect":

                    return httpx.Response(
                        302,
                        headers={
                            "Location": "https://example.com"
                        }
                    )

                return httpx.Response(
                    200,
                    json={
                        "connected": True,
                        "query_successful": True,
                        "database_account":
                            "company_lab_app@127.0.0.1",
                        "database_name": "company_lab_db",
                        "employee_count": 3,
                        "schema_privileges": [
                            "DELETE",
                            "INSERT",
                            "SELECT",
                            "UPDATE"
                        ]
                    }
                )

            if path == "/diagnostics/users/42/access":

                return httpx.Response(
                    200,
                    json={
                        "user_id": (
                            43 if mode == "wrong_identity"
                            else 42
                        ),
                        "username": "different" if mode == "renamed" else "priya",
                        "role": "Employee",
                        "is_active": True,
                        "effective_permissions": [
                            "notices.read"
                        ],
                        "resource_access": [
                            {
                                "resource_key": "salary_records",
                                "required_permission": "salary.read",
                                "access_allowed": False
                            }
                        ]
                    }
                )

            raise AssertionError(
                "Unexpected diagnostic endpoint"
            )

        transport = httpx.MockTransport(handler)

        monkeypatch.setattr(
            diagnostic_engine,
            "make_client",
            lambda: original_factory(
                transport=transport
            )
        )

        return calls

    return install


def test_access_diagnostics(
    make_ticket,
    mock_http
):

    ticket_id = make_ticket(
        "ACCESS_PERMISSION"
    )

    calls = mock_http()

    endpoint = (
        f"/tickets/{ticket_id}/diagnostics"
    )

    response = client.post(
        endpoint,
        json={},
        headers=headers("meera")
    )

    assert response.status_code == 201

    results = response.json()

    assert len(results) == 4
    assert len(calls) == 4

    assert all(
        result["status"] == "COLLECTED"
        for result in results
    )

    snapshot = next(
        result for result in results
        if result["test_function"]
        == "employee_access_snapshot"
    )

    evidence = snapshot["observed_result"]["data"]

    assert evidence["role"] == "Employee"

    assert evidence["resource_access"][0][
        "access_allowed"
    ] is False

    assert snapshot["parameters_snapshot"][
        "company_user_id"
    ] == 42

    # Retrieve persisted evidence from MySQL
    history = client.get(
        endpoint,
        headers=headers("meera")
    )

    assert history.status_code == 200

    assert history.json() == list(
        reversed(results)
    )

    assert diagnostic_engine.get_diagnostic_key() not in (
        response.text
    )


@pytest.mark.parametrize(
    "category",
    [
        "APPLICATION_FAILURE",
        "DATABASE_CONNECTIVITY"
    ]
)
def test_general_diagnostics(
    make_ticket,
    mock_http,
    category
):

    ticket_id = make_ticket(category)

    calls = mock_http()

    response = client.post(
        f"/tickets/{ticket_id}/diagnostics",
        json={},
        headers=headers("meera")
    )

    assert response.status_code == 201
    assert len(response.json()) == 3
    assert len(calls) == 3

    assert all(
        result["status"] == "COLLECTED"
        for result in response.json()
    )


@pytest.mark.parametrize(
    "category,payload",
    [
        ("ACCESS_PERMISSION", {"company_user_id": 43}),
        (
            "DATABASE_CONNECTIVITY",
            {"company_user_id": 42}
        )
    ]
)
def test_invalid_diagnostic_parameters(
    make_ticket,
    mock_http,
    category,
    payload
):

    ticket_id = make_ticket(category)

    calls = mock_http()

    response = client.post(
        f"/tickets/{ticket_id}/diagnostics",
        json=payload,
        headers=headers("meera")
    )

    assert response.status_code == 422
    assert calls == []


@pytest.mark.parametrize(
    "username,expected",
    [
        ("priya", 403),
        ("arun", 403),
        ("vikram", 404)
    ]
)
def test_diagnostic_authorization(
    make_ticket,
    mock_http,
    username,
    expected
):

    ticket_id = make_ticket(
        "ACCESS_PERMISSION"
    )

    calls = mock_http()

    endpoint = (
        f"/tickets/{ticket_id}/diagnostics"
    )

    response = client.post(
        endpoint,
        json={},
        headers=headers(username)
    )

    assert response.status_code == expected

    response = client.get(
        endpoint,
        headers=headers(username)
    )

    assert response.status_code == expected

    assert calls == []


def test_admin_diagnostics(
    make_ticket,
    mock_http
):

    ticket_id = make_ticket(
        "DATABASE_CONNECTIVITY"
    )

    mock_http()

    response = client.post(
        f"/tickets/{ticket_id}/diagnostics",
        json={},
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 201

    assert all(
        result["parameters_snapshot"]["requested_by"]
        == user_id("helpdesk_admin")
        for result in response.json()
    )


def test_missing_authentication():

    response = client.post(
        "/tickets/1/diagnostics",
        json={}
    )

    assert response.status_code == 401

    response = client.get(
        "/tickets/1/diagnostics"
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "mode,expected_http_status",
    [
        ("unavailable", 503),
        ("connection_error", None),
        ("invalid_response", 200),
        ("redirect", 302)
    ]
)
def test_diagnostic_errors(
    make_ticket,
    mock_http,
    mode,
    expected_http_status
):

    ticket_id = make_ticket(
        "ACCESS_PERMISSION"
    )

    calls = mock_http(mode)

    response = client.post(
        f"/tickets/{ticket_id}/diagnostics",
        json={},
        headers=headers("meera")
    )

    assert response.status_code == 201

    results = response.json()

    assert len(results) == 4

    database_result = next(
        result for result in results
        if result["test_function"]
        == "database_diagnostics"
    )

    assert database_result["status"] == "ERROR"

    assert database_result["observed_result"][
        "http_status"
    ] == expected_http_status

    assert database_result["error_message"]

    # Other diagnostics must continue
    assert sum(
        result["status"] == "COLLECTED"
        for result in results
    ) == 3

    assert len(calls) == 4


def test_employee_identity_mismatch(
    make_ticket,
    mock_http
):

    ticket_id = make_ticket(
        "ACCESS_PERMISSION"
    )

    mock_http("wrong_identity")

    response = client.post(
        f"/tickets/{ticket_id}/diagnostics",
        json={},
        headers=headers("meera")
    )

    assert response.status_code == 201

    snapshot = response.json()[-1]

    assert snapshot["status"] == "ERROR"

    assert "data" not in (
        snapshot["observed_result"]
    )


def test_unapproved_target():

    with pytest.raises(
        diagnostic_engine.DiagnosticConfigurationError
    ):

        diagnostic_engine.collect_diagnostics(
            "https://example.com"
        )


def test_unknown_ticket():

    response = client.post(
        "/tickets/2147483647/diagnostics",
        json={},
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404

def test_changed_target_username_not_exposed(make_ticket, mock_http):
    ticket_id = make_ticket("ACCESS_PERMISSION")
    mock_http("renamed")
    url = f"/tickets/{ticket_id}/diagnostics"
    response = client.post(url, json={}, headers=headers("meera"))
    assert response.status_code == 409
    assert "different" not in response.text
    assert client.get(url, headers=headers("meera")).json() == []
