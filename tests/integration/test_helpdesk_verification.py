import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.core.database import get_connection

from helpdesk.repositories import (
    ticket_repository,
    diagnostic_repository,
    investigation_repository,
    corrective_action_repository,
    verification_repository,
    activity_repository
)

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.asset_repository import (
    list_assets
)

from helpdesk.schemas.investigation import (
    InvestigationConfirm
)

from helpdesk.services.auth_service import (
    create_access_token
)

from helpdesk.engines import verification_executor

from helpdesk.engines.verification_engine import (
    evaluate_check
)


client = TestClient(app)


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


class TemporaryConnection:

    def __init__(self, connection):

        self.connection = connection

    def __getattr__(self, name):

        return getattr(self.connection, name)

    def commit(self):

        # Keep changes temporary until test cleanup.
        pass

    def close(self):

        pass

    def rollback(self):

        # Roll back only the current operation,
        # preserving earlier test setup records.

        cursor = self.connection.cursor()

        try:

            cursor.execute(
                "ROLLBACK TO SAVEPOINT verification_operation"
            )

        finally:

            cursor.close()


@pytest.fixture
def db(monkeypatch):

    connection = get_connection()
    connection.autocommit = False
    connection.start_transaction()

    wrapper = TemporaryConnection(connection)

    def temporary_connection():

        cursor = connection.cursor()

        try:

            cursor.execute(
                "SAVEPOINT verification_operation"
            )

        finally:

            cursor.close()

        return wrapper

    for repository in (
        ticket_repository,
        diagnostic_repository,
        investigation_repository,
        corrective_action_repository,
        verification_repository,
        activity_repository
    ):

        monkeypatch.setattr(
            repository,
            "get_connection",
            temporary_connection
        )

    try:

        yield connection

    finally:

        connection.rollback()
        connection.close()


@pytest.fixture
def simulate(monkeypatch):

    def configure(outcome="PASSED"):

        def execute_checks(base_url, checks):

            assert base_url == (
                "http://127.0.0.1:8001"
            )

            results = []

            for check in checks:

                actual = dict(
                    check["expected_result"]
                )

                if check["test_function"] == "access_policy":

                    if outcome == "FAILED":

                        actual["role"] = "Admin"

                        actual["effective_permissions"] = [
                            "notices.read",
                            "employees.read",
                            "salary.read",
                            "settings.read"
                        ]

                    elif outcome == "INCONCLUSIVE":

                        results.append(
                            evaluate_check(
                                check,
                                error_message=
                                    "Simulated network timeout"
                            )
                        )

                        continue

                results.append(
                    evaluate_check(
                        check,
                        actual
                    )
                )

            return results

        monkeypatch.setattr(
            verification_executor,
            "execute_checks",
            execute_checks
        )

    return configure


@pytest.fixture
def make_case(db, simulate, scoped_employee):

    simulate("PASSED")

    def create(record_action=True):

        asset = next(
            asset
            for asset in list_assets()
            if asset["asset_name"] == "Company Lab"
        )

        engineer = {
            "user_id": user_id("meera"),
            "role": "engineer"
        }

        # Create and automatically classify an incident.

        ticket = ticket_repository.create_ticket(
            title="Temporary verification test",
            description="Access denied to salary records.",
            asset_id=asset["asset_id"],
            reported_by=user_id("priya")
        )

        ticket_id = ticket["ticket_id"]

        assert ticket["assigned_engineer_id"] == (
            engineer["user_id"]
        )

        scoped_employee(db, ticket_id)

        # Collect simulated diagnostic evidence.

        context = diagnostic_repository.get_context(
            ticket_id,
            engineer
        )

        evidence = diagnostic_repository.save_results(
            context,
            engineer,
            [
                {
                    "test_name": "Employee access snapshot",

                    "test_function":
                        "employee_access_snapshot",

                    "parameters_snapshot": {
                        "company_user_id": 42
                    },

                    "observed_result": {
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
                                    "resource_key":
                                        "salary_records",
                                    "required_permission":
                                        "salary.read",
                                    "access_allowed": False
                                }
                            ]
                        }
                    },

                    "status": "COLLECTED",
                    "error_message": None
                }
            ]
        )

        # Start and confirm the investigation.

        investigation_repository.start_investigation(
            ticket_id,
            engineer
        )

        investigation_repository.confirm_investigation(
            ticket_id,
            engineer,
            InvestigationConfirm(
                root_cause=
                    "Incorrect employee role assignment.",

                contract_version_id=ticket[
                    "provisional_contract_version_id"
                ],

                diagnostic_id=evidence[0][
                    "diagnostic_id"
                ],

                profile_key="ACCESS"
            )
        )

        # Submit the repair for verification.

        if record_action:

            corrective_action_repository.record_action(
                ticket_id,
                engineer,
                "Restored the approved HR role."
            )

        return ticket_id

    return create


def endpoint(ticket_id):

    return f"/tickets/{ticket_id}/verification"


def verify(ticket_id, username="meera"):

    return client.post(
        endpoint(ticket_id),
        headers=headers(username)
    )


def current_ticket(ticket_id):

    response = client.get(
        f"/tickets/{ticket_id}",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 200

    return response.json()


def history(ticket_id, username="meera"):

    response = client.get(
        endpoint(ticket_id),
        headers=headers(username)
    )

    assert response.status_code == 200

    return response.json()


@pytest.mark.parametrize(
    "outcome,ticket_status",
    [
        ("PASSED", "VERIFIED_RESOLVED"),

        ("FAILED", "VERIFICATION_FAILED"),

        ("INCONCLUSIVE", "EVIDENCE_REQUIRED")
    ]
)
def test_verification_outcomes(
    make_case,
    simulate,
    outcome,
    ticket_status
):

    ticket_id = make_case()

    simulate(outcome)

    response = verify(ticket_id)

    assert response.status_code == 201

    report = response.json()

    attempt = report["attempt"]

    results = report["results"]

    assert attempt["outcome"] == outcome

    assert attempt["attempt_number"] == 1

    assert attempt["ticket_id"] == ticket_id

    assert attempt["initiated_by"] == user_id("meera")

    assert attempt["completed_at"] is not None

    assert attempt["decision_reason"]

    assert len(results) == 4

    assert all(
        result["attempt_id"] == attempt["attempt_id"]
        for result in results
    )

    assert all(
        result["is_mandatory"]
        for result in results
    )

    if outcome == "PASSED":

        assert all(
            result["status"] == "PASSED"
            for result in results
        )

    else:

        assert any(
            result["status"] == outcome
            for result in results
        )

    # Verify the actual persisted ticket status.

    ticket = current_ticket(ticket_id)

    assert ticket["status"] == ticket_status

    assert ticket["confirmed_contract_version_id"] == (
        attempt["contract_version_id"]
    )

    # Retrieve the saved verification report.

    saved = client.get(
        endpoint(ticket_id)
        + f"/{attempt['attempt_id']}",
        headers=headers("helpdesk_admin")
    )

    assert saved.status_code == 200

    assert saved.json() == report

    assert history(ticket_id) == [attempt]

    # Verify the recorded audit decision.

    response = client.get(
        f"/tickets/{ticket_id}/audit",
        headers=headers("meera")
    )

    assert response.status_code == 200

    events = response.json()

    assert events[-2]["event_type"] == (
        "VERIFICATION_STARTED"
    )

    assert events[-1]["event_type"] == (
        "VERIFICATION_COMPLETED"
    )

    assert events[-1]["actor_type"] == "SYSTEM"

    assert events[-1]["event_details"]["outcome"] == (
        outcome
    )

    assert events[-1]["event_details"]["ticket_status"] == (
        ticket_status
    )

    # Verify that both users received the outcome.

    expected_message = {
        "PASSED": "verified and resolved",
        "FAILED": "Verification failed",
        "INCONCLUSIVE": "additional evidence"
    }[outcome]

    for username in ("priya", "meera"):

        response = client.get(
            "/notifications",
            params={"limit": 100},
            headers=headers(username)
        )

        assert response.status_code == 200

        assert any(
            item["ticket_id"] == ticket_id
            and expected_message in item["message"]
            for item in response.json()
        )


@pytest.mark.parametrize(
    "username,post_status,get_status",
    [
        ("priya", 403, 403),
        ("vikram", 404, 404),
        ("helpdesk_admin", 403, 200)
    ]
)
def test_verification_authorization(
    make_case,
    username,
    post_status,
    get_status
):

    ticket_id = make_case()

    assert verify(
        ticket_id,
        username
    ).status_code == post_status

    response = client.get(
        endpoint(ticket_id),
        headers=headers(username)
    )

    assert response.status_code == get_status

    assert history(ticket_id) == []


@pytest.mark.parametrize(
    "status",
    [
        "ASSIGNED",
        "INVESTIGATING",
        "VERIFIED_RESOLVED"
    ]
)
def test_invalid_verification_state(
    make_case,
    db,
    status
):

    ticket_id = make_case()

    cursor = db.cursor()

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

    assert verify(ticket_id).status_code == 409

    assert history(ticket_id) == []


def test_verified_ticket_cannot_be_verified_again(
    make_case
):

    ticket_id = make_case()

    assert verify(ticket_id).status_code == 201

    assert verify(ticket_id).status_code == 409

    assert len(history(ticket_id)) == 1


def test_inconclusive_attempt_can_be_retried(
    make_case,
    simulate
):

    ticket_id = make_case()

    simulate("INCONCLUSIVE")

    first = verify(ticket_id)

    assert first.status_code == 201

    first_attempt = first.json()["attempt"]

    assert first_attempt["outcome"] == "INCONCLUSIVE"

    # Network evidence is now available.

    simulate("PASSED")

    second = verify(ticket_id)

    assert second.status_code == 201

    second_attempt = second.json()["attempt"]

    assert second_attempt["outcome"] == "PASSED"

    assert second_attempt["attempt_number"] == 2

    # The same corrective action can be verified again.

    assert second_attempt["action_id"] == (
        first_attempt["action_id"]
    )

    assert current_ticket(ticket_id)["status"] == (
        "VERIFIED_RESOLVED"
    )

    assert len(history(ticket_id)) == 2


def test_failed_attempt_requires_new_repair(
    make_case,
    simulate
):

    ticket_id = make_case()

    simulate("FAILED")

    first = verify(ticket_id)

    assert first.status_code == 201

    first_attempt = first.json()["attempt"]

    assert first_attempt["outcome"] == "FAILED"

    # Retrying without another repair is rejected.

    assert verify(ticket_id).status_code == 409

    # Record a new corrective action.

    response = client.post(
        f"/tickets/{ticket_id}/corrective-actions",
        json={
            "action_description":
                "Removed excessive permissions and restored HR."
        },
        headers=headers("meera")
    )

    assert response.status_code == 201

    new_action_id = response.json()["action"]["action_id"]

    simulate("PASSED")

    second = verify(ticket_id)

    assert second.status_code == 201

    second_attempt = second.json()["attempt"]

    assert second_attempt["outcome"] == "PASSED"

    assert second_attempt["attempt_number"] == 2

    assert second_attempt["action_id"] == new_action_id

    assert second_attempt["action_id"] != (
        first_attempt["action_id"]
    )

    attempts = history(ticket_id)

    assert [item["outcome"] for item in attempts] == [
        "PASSED",
        "FAILED"
    ]


def test_missing_corrective_action(make_case, db):

    ticket_id = make_case(record_action=False)

    cursor = db.cursor()

    try:

        # Simulate an inconsistent ticket state.

        cursor.execute(
            """
            UPDATE tickets
            SET status = 'PENDING_VERIFICATION'
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

    finally:

        cursor.close()

    response = verify(ticket_id)

    assert response.status_code == 409

    assert history(ticket_id) == []


def test_attempt_belongs_to_requested_ticket(make_case):

    first_ticket = make_case()

    second_ticket = make_case()

    response = verify(first_ticket)

    assert response.status_code == 201

    attempt_id = response.json()["attempt"]["attempt_id"]

    # An attempt cannot be retrieved through
    # an unrelated ticket URL.

    response = client.get(
        endpoint(second_ticket) + f"/{attempt_id}",
        headers=headers("meera")
    )

    assert response.status_code == 404


def test_failed_persistence_rolls_back_verification(
    make_case,
    monkeypatch,
    db
):

    ticket_id = make_case()

    def fail_notification(*args, **kwargs):

        raise RuntimeError(
            "Simulated persistence failure"
        )

    monkeypatch.setattr(
        activity_repository,
        "notify_reporter",
        fail_notification
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated persistence failure"
    ):

        verify(ticket_id)

    # The ticket must not be incorrectly closed.

    assert current_ticket(ticket_id)["status"] == (
        "PENDING_VERIFICATION"
    )

    # No partially saved verification attempt.

    assert history(ticket_id) == []

    cursor = db.cursor()

    try:

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM audit_logs
            WHERE ticket_id = %s
                AND event_type IN (
                    'VERIFICATION_STARTED',
                    'VERIFICATION_COMPLETED'
                )
            """,
            (ticket_id,)
        )

        assert cursor.fetchone()[0] == 0

    finally:

        cursor.close()


def test_missing_authentication():

    assert client.post(
        endpoint(1)
    ).status_code == 401

    assert client.get(
        endpoint(1)
    ).status_code == 401

    assert client.get(
        endpoint(1) + "/1"
    ).status_code == 401


def test_invalid_contract_parameters(
    make_case,
    db,
    monkeypatch
):

    ticket_id = make_case()

    cursor = db.cursor()

    try:

        cursor.execute(
            """
            UPDATE tickets
            SET ticket_parameters = JSON_REMOVE(
                ticket_parameters,
                '$.expected_role'
            )
            WHERE ticket_id = %s
            """,
            (ticket_id,)
        )

    finally:

        cursor.close()

    def unexpected_execution(*args, **kwargs):

        pytest.fail(
            "Invalid contract must not be executed"
        )

    monkeypatch.setattr(
        verification_executor,
        "execute_checks",
        unexpected_execution
    )

    response = verify(ticket_id)

    assert response.status_code == 409

    assert history(ticket_id) == []

    assert current_ticket(ticket_id)["status"] == (
        "PENDING_VERIFICATION"
    )

@pytest.mark.parametrize("change", [
    "scope_revision=scope_revision+1",
    "ticket_parameters=JSON_SET(ticket_parameters, '$._investigation.binding.ticket_id', 0)",
    "ticket_parameters=JSON_SET(ticket_parameters, '$.expected_role', 'Admin')",
    "ticket_parameters=JSON_SET(ticket_parameters, '$.resource_key', 'employee_records')",
    "ticket_parameters=JSON_SET(ticket_parameters, '$.company_user_id', 2)",
    "scope_revision=0, incident_scope=NULL, affected_resource_key=NULL, affected_operation=NULL",
    "scope_revision=2, incident_scope=JSON_OBJECT('kind','UNKNOWN'), affected_resource_key=NULL, affected_operation=NULL",
    "retired",
])
def test_stale_or_uncovered_incident_never_closes(make_case, db, change):
    ticket = make_case()
    with db.cursor() as cursor:
        if change == "retired":
            cursor.execute("""UPDATE employee_identity_mappings SET deactivated_by=created_by,
                              deactivated_at=CURRENT_TIMESTAMP(6) WHERE target_user_id=42""")
        else:
            cursor.execute(f"UPDATE tickets SET {change} WHERE ticket_id=%s", (ticket,))
    assert verify(ticket).status_code == 409
    assert history(ticket) == []
    assert current_ticket(ticket)["status"] == "PENDING_VERIFICATION"
