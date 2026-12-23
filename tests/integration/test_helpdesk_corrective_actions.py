import json

import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app
from helpdesk.core.database import get_connection

from helpdesk.repositories import (
    investigation_repository,
    corrective_action_repository
)

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.schemas.investigation import (
    InvestigationConfirm
)

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)

ACTION = {
    "action_description":
        "Restored Priya's approved HR role."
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

    for repository in (
        investigation_repository,
        corrective_action_repository
    ):

        monkeypatch.setattr(
            repository,
            "get_connection",
            lambda: wrapper
        )

    def create(
        status="INVESTIGATING",
        confirmed=True
    ):

        engineer = {
            "user_id": user_id("meera"),
            "role": "engineer"
        }

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT
                    contract_version_id,
                    category_id,
                    asset_id
                FROM resolution_contracts
                WHERE contract_code = 'ACCESS_RECOVERY'
                ORDER BY version_number DESC
                LIMIT 1
                """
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
                    "Temporary corrective action test",
                    "Access denied",
                    user_id("priya"),
                    contract["asset_id"],
                    engineer["user_id"],
                    contract["category_id"],
                    contract["contract_version_id"],
                    "{}"
                )
            )

            ticket_id = cursor.lastrowid

            mapping_id = scoped_employee(connection, ticket_id, "salary_records")
            parameters = {
                "scope_revision": 1, "mapping_id": mapping_id,
                "company_user_id": 42,
                "asset_id": contract["asset_id"],
                "category_code": "ACCESS_PERMISSION"
            }

            evidence = {
                "http_status": 200,
                "data": {
                    "user_id": 42,
                    "username": "priya",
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
            }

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
                    %s, %s, 'COLLECTED', NULL
                )
                """,
                (
                    ticket_id,
                    contract["contract_version_id"],
                    "Temporary employee access evidence",
                    "employee_access_snapshot",
                    json.dumps(parameters),
                    json.dumps(evidence)
                )
            )

            diagnostic_id = cursor.lastrowid

        finally:
            cursor.close()

        investigation_repository.start_investigation(
            ticket_id,
            engineer
        )

        if confirmed:

            data = InvestigationConfirm(
                root_cause="Incorrect employee role assignment.",
                contract_version_id=contract[
                    "contract_version_id"
                ],
                diagnostic_id=diagnostic_id,
                profile_key="ACCESS"
            )

            investigation_repository.confirm_investigation(
                ticket_id,
                engineer,
                data
            )

        # Set the required initial state for the test
        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                UPDATE tickets
                SET status = %s
                WHERE ticket_id = %s
                """,
                (status, ticket_id)
            )

        finally:
            cursor.close()

        return ticket_id, connection

    try:
        yield create

    finally:
        connection.rollback()
        connection.close()


def endpoint(ticket_id):

    return f"/tickets/{ticket_id}/corrective-actions"


def submit(ticket_id, username="meera", payload=None):

    return client.post(
        endpoint(ticket_id),
        json=ACTION if payload is None else payload,
        headers=headers(username)
    )


def test_successful_corrective_action(make_case):

    ticket_id, connection = make_case()

    before = client.get(
        f"/tickets/{ticket_id}/investigation",
        headers=headers("meera")
    ).json()

    response = submit(ticket_id)

    assert response.status_code == 201

    result = response.json()

    assert result["ticket_status"] == (
        "PENDING_VERIFICATION"
    )

    action = result["action"]

    assert action["ticket_id"] == ticket_id

    assert action["engineer_id"] == user_id("meera")

    assert action["action_description"] == (
        ACTION["action_description"]
    )

    # Retrieve the stored action
    history = client.get(
        endpoint(ticket_id),
        headers=headers("meera")
    )

    assert history.status_code == 200
    assert history.json() == [action]

    # Verify the actual ticket state
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT
                status,
                confirmed_contract_version_id,
                ticket_parameters,
                root_cause
            FROM tickets
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

        ticket = cursor.fetchone()

        assert ticket["status"] == (
            "PENDING_VERIFICATION"
        )

        assert ticket["confirmed_contract_version_id"] == (
            before["confirmed_contract_version_id"]
        )

        assert json.loads(
            ticket["ticket_parameters"]
        ) == before["ticket_parameters"]

        assert ticket["root_cause"] == before["root_cause"]

    finally:
        cursor.close()


def test_duplicate_submission_rejected(make_case):

    ticket_id, _ = make_case()

    assert submit(ticket_id).status_code == 201
    assert submit(ticket_id).status_code == 409

    history = client.get(
        endpoint(ticket_id),
        headers=headers("meera")
    )

    assert len(history.json()) == 1


@pytest.mark.parametrize(
    "status",
    [
        "VERIFICATION_FAILED",
        "EVIDENCE_REQUIRED"
    ]
)
def test_corrective_action_retry(make_case, status):

    ticket_id, connection = make_case()

    first = submit(ticket_id)

    assert first.status_code == 201

    # Simulate a future verification outcome
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            UPDATE tickets
            SET status = %s
            WHERE ticket_id = %s
            """,
            (status, ticket_id)
        )

    finally:
        cursor.close()

    second = submit(
        ticket_id,
        payload={
            "action_description":
                "Performed an additional corrective action."
        }
    )

    assert second.status_code == 201

    assert second.json()["ticket_status"] == (
        "PENDING_VERIFICATION"
    )

    history = client.get(
        endpoint(ticket_id),
        headers=headers("meera")
    ).json()

    assert len(history) == 2

    assert history[0]["action_id"] == (
        second.json()["action"]["action_id"]
    )

    assert history[1]["action_id"] == (
        first.json()["action"]["action_id"]
    )


@pytest.mark.parametrize(
    "status",
    [
        "ASSIGNED",
        "PENDING_VERIFICATION",
        "VERIFIED_RESOLVED"
    ]
)
def test_invalid_ticket_state(make_case, status):

    ticket_id, _ = make_case(status=status)

    response = submit(ticket_id)

    assert response.status_code == 409


def test_unconfirmed_investigation(make_case):

    ticket_id, _ = make_case(confirmed=False)

    response = submit(ticket_id)

    assert response.status_code == 409


@pytest.mark.parametrize(
    "username,expected",
    [
        ("priya", 403),
        ("vikram", 404),
        ("helpdesk_admin", 403)
    ]
)
def test_unauthorized_submission(
    make_case,
    username,
    expected
):

    ticket_id, _ = make_case()

    response = submit(ticket_id, username)

    assert response.status_code == expected


@pytest.mark.parametrize(
    "username,expected",
    [
        ("meera", 200),
        ("helpdesk_admin", 200),
        ("priya", 403),
        ("vikram", 404)
    ]
)
def test_action_history_visibility(
    make_case,
    username,
    expected
):

    ticket_id, _ = make_case()

    assert submit(ticket_id).status_code == 201

    response = client.get(
        endpoint(ticket_id),
        headers=headers(username)
    )

    assert response.status_code == expected

    if expected == 200:
        assert len(response.json()) == 1


def test_missing_authentication():

    response = client.post(
        endpoint(1),
        json=ACTION
    )

    assert response.status_code == 401

    response = client.get(endpoint(1))

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"action_description": "   "},
        {**ACTION, "engineer_id": 999},
        {**ACTION, "status": "VERIFIED_RESOLVED"}
    ]
)
def test_invalid_action_input(make_case, payload):

    ticket_id, _ = make_case()

    response = submit(
        ticket_id,
        payload=payload
    )

    assert response.status_code == 422


def test_unknown_ticket():

    response = submit(2147483647)

    assert response.status_code == 404