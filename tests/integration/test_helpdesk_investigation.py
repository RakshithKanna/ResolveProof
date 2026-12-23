import json

import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.core.database import get_connection

from helpdesk.repositories import (
    investigation_repository
)

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)


CASES = {
    "ACCESS_PERMISSION": (
        "ACCESS_RECOVERY",
        "ACCESS",
        "employee_access_snapshot",
        "meera"
    ),

    "APPLICATION_FAILURE": (
        "APPLICATION_RECOVERY",
        "APPLICATION",
        "application_health",
        "meera"
    ),

    "DATABASE_CONNECTIVITY": (
        "DATABASE_RECOVERY",
        "DATABASE",
        "database_diagnostics",
        "vikram"
    )
}


def user_id(username):

    user = find_login_user(username)

    assert user is not None

    return user["user_id"]


def headers(username):

    token = create_access_token(
        user_id(username)
    )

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

    def close(self):
        pass


@pytest.fixture
def make_case(monkeypatch, scoped_employee):

    connection = get_connection()
    connection.autocommit = False

    wrapper = RollbackConnection(connection)

    monkeypatch.setattr(
        investigation_repository,
        "get_connection",
        lambda: wrapper
    )

    def create(
        category="ACCESS_PERMISSION",
        observed_username="priya"
    ):

        (
            contract_code,
            profile_key,
            test_function,
            engineer
        ) = CASES[category]

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT
                    contract_version_id,
                    category_id,
                    asset_id
                FROM resolution_contracts
                WHERE contract_code = %s
                ORDER BY version_number DESC
                LIMIT 1
                """,
                (contract_code,)
            )

            contract = cursor.fetchone()

            assert contract is not None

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
                    "Temporary investigation test",
                    "Temporary test incident",
                    user_id("priya"),
                    contract["asset_id"],
                    user_id(engineer),
                    contract["category_id"],
                    contract["contract_version_id"],
                    "{}"
                )
            )

            ticket_id = cursor.lastrowid

            mapping_id = scoped_employee(connection, ticket_id, "salary_records" if category == "ACCESS_PERMISSION" else "employee_records")
            parameters = {
                "scope_revision": 1, "mapping_id": mapping_id,
                "asset_id": contract["asset_id"],
                "category_code": category
            }

            status = "COLLECTED"

            error_message = None

            observed = {"http_status": 200}

            if category == "ACCESS_PERMISSION":

                parameters["company_user_id"] = 42

                observed["data"] = {
                    "user_id": 42,
                    "username": observed_username,
                    "role": "Employee",
                    "is_active": True,
                    "effective_permissions": [
                        "notices.read"
                    ]
                }

            elif category == "APPLICATION_FAILURE":

                observed["data"] = {
                    "service": "company_lab",
                    "status": "healthy"
                }

            else:

                observed = {"http_status": 503}
                status = "ERROR"

                error_message = (
                    "Diagnostic endpoint returned HTTP 503"
                )

            cursor.execute(
                """
                INSERT INTO diagnostic_results (
                    ticket_id,
                    contract_version_id,
                    test_name,
                    test_function,
                    parameters_snapshot,
                    observed_result,
                    status,
                    error_message
                )
                VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                """,
                (
                    ticket_id,
                    contract["contract_version_id"],
                    "Temporary diagnostic evidence",
                    test_function,
                    json.dumps(parameters),
                    json.dumps(observed),
                    status,
                    error_message
                )
            )

            return {
                "ticket_id": ticket_id,
                "contract_id": contract["contract_version_id"],
                "category_id": contract["category_id"],
                "diagnostic_id": cursor.lastrowid,
                "profile_key": profile_key,
                "engineer": engineer
            }

        finally:
            cursor.close()

    try:

        yield create

    finally:
        connection.rollback()
        connection.close()


def endpoint(case):

    return (
        f"/tickets/{case['ticket_id']}/investigation"
    )


def start(case, username=None):

    return client.post(
        endpoint(case) + "/start",
        headers=headers(
            username or case["engineer"]
        )
    )


def confirm(case, **changes):

    payload = {
        "root_cause": "Engineer investigation findings recorded.",
        "contract_version_id": case["contract_id"],
        "diagnostic_id": case["diagnostic_id"],
        "profile_key": case["profile_key"]
    }

    payload.update(changes)

    return client.post(
        endpoint(case) + "/confirm",
        json=payload,
        headers=headers(case["engineer"])
    )


def test_start_investigation(make_case):

    case = make_case()

    response = start(case)

    assert response.status_code == 200

    assert response.json()["status"] == (
        "INVESTIGATING"
    )


@pytest.mark.parametrize(
    "username,expected",
    [
        ("priya", 403),
        ("vikram", 404),
        ("helpdesk_admin", 403)
    ]
)
def test_unauthorized_start(
    make_case,
    username,
    expected
):

    case = make_case()

    response = start(case, username)

    assert response.status_code == expected


def test_repeated_start(make_case):

    case = make_case()

    assert start(case).status_code == 200
    assert start(case).status_code == 409


@pytest.mark.parametrize(
    "category",
    [
        "ACCESS_PERMISSION",
        "APPLICATION_FAILURE",
        "DATABASE_CONNECTIVITY"
    ]
)
def test_confirm_investigation(
    make_case,
    category
):

    case = make_case(category)

    assert start(case).status_code == 200

    response = confirm(case)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "INVESTIGATING"

    assert data["confirmed_category_id"] == (
        case["category_id"]
    )

    assert data["confirmed_contract_version_id"] == (
        case["contract_id"]
    )

    assert data["root_cause"]

    parameters = data["ticket_parameters"]

    assert parameters["authorized_account_alias"] == (
        "priya"
    )

    assert parameters["_investigation"]["binding"]["target_user_id"] == 42
    assert parameters["_investigation"] == {
        "binding": parameters["_investigation"]["binding"],
        "profile_key": case["profile_key"],
        "diagnostic_id": case["diagnostic_id"],
        "confirmed_by": user_id(case["engineer"])
    }

    if category == "ACCESS_PERMISSION":

        assert parameters["company_user_id"] == 42

        assert parameters["expected_role"] == "HR"

        assert set(
            parameters["expected_permissions"]
        ) == {
            "notices.read",
            "employees.read",
            "salary.read"
        }

        assert parameters["resource_key"] == (
            "salary_records"
        )

        assert parameters["prohibited_resource_key"] == (
            "system_settings"
        )

    else:

        assert parameters["resource_key"] == (
            "employee_records"
        )

        assert parameters["expected_content"] == (
            "Sample employee records."
        )

        assert parameters[
            "unauthorized_account_alias"
        ] == "arun"

    # Retrieve the investigation from the database
    saved = client.get(
        endpoint(case),
        headers=headers(case["engineer"])
    )

    assert saved.status_code == 200
    assert saved.json() == data


def test_wrong_employee_identity(make_case):

    case = make_case(
        observed_username="arun"
    )

    assert start(case).status_code == 200

    response = confirm(case)

    assert response.status_code == 422


def test_contract_downgrade_rejected(make_case):

    case = make_case()

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            SELECT contract_version_id
            FROM resolution_contracts
            WHERE contract_code = 'ACCESS_RECOVERY'
                AND version_number = 1
            """
        )

        old_contract_id = cursor.fetchone()[0]

    finally:
        cursor.close()
        connection.close()

    assert start(case).status_code == 200

    response = confirm(
        case,
        contract_version_id=old_contract_id
    )

    assert response.status_code == 409


def test_wrong_recovery_profile(make_case):

    case = make_case()

    assert start(case).status_code == 200

    response = confirm(
        case,
        profile_key="DATABASE"
    )

    assert response.status_code == 422


def test_evidence_from_another_ticket(make_case):

    first = make_case()
    second = make_case()

    assert start(first).status_code == 200

    response = confirm(
        first,
        diagnostic_id=second["diagnostic_id"]
    )

    assert response.status_code == 404


def test_confirmation_before_start(make_case):

    case = make_case()

    response = confirm(case)

    assert response.status_code == 409


def test_repeated_confirmation(make_case):

    case = make_case()

    assert start(case).status_code == 200

    assert confirm(case).status_code == 200
    assert confirm(case).status_code == 409


def test_expected_value_manipulation(make_case):

    case = make_case()

    assert start(case).status_code == 200

    response = confirm(
        case,
        expected_role="Admin"
    )

    assert response.status_code == 422


def test_investigation_visibility(make_case):

    case = make_case()

    for username, expected in [
        ("meera", 200),
        ("vikram", 404),
        ("priya", 403),
        ("helpdesk_admin", 200)
    ]:

        response = client.get(
            endpoint(case),
            headers=headers(username)
        )

        assert response.status_code == expected