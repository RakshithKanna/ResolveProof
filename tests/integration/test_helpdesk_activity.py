from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app
from helpdesk.core.database import get_connection

from helpdesk.repositories import (
    activity_repository,
    ticket_repository,
    diagnostic_repository,
    investigation_repository,
    corrective_action_repository
)

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.asset_repository import (
    list_assets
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

    return {"Authorization": f"Bearer {token}"}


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
def db(monkeypatch):

    connection = get_connection()
    connection.autocommit = False

    wrapper = RollbackConnection(connection)

    for repository in (
        activity_repository,
        ticket_repository,
        diagnostic_repository,
        investigation_repository,
        corrective_action_repository
    ):

        monkeypatch.setattr(
            repository,
            "get_connection",
            lambda: wrapper
        )

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


def ticket_payload():

    asset = next(
        item for item in list_assets()
        if item["asset_name"] == "Company Lab"
    )

    return {
        "title": f"Activity test {uuid4().hex}",
        "description": "Access denied when viewing salary records.",
        "asset_id": asset["asset_id"]
    }


@pytest.fixture
def ticket(db, scoped_employee):

    response = client.post(
        "/tickets",
        json=ticket_payload(),
        headers=headers("priya")
    )

    assert response.status_code == 201

    data = response.json()

    assert data["assigned_engineer_id"] == (
        user_id("meera")
    )

    scoped_employee(db, data["ticket_id"])
    return data


def audit(ticket_id, username="meera"):

    return client.get(
        f"/tickets/{ticket_id}/audit",
        headers=headers(username)
    )


def notifications(username, ticket_id, unread_only=False):

    response = client.get(
        "/notifications",
        params={
            "unread_only": unread_only,
            "limit": 100
        },
        headers=headers(username)
    )

    assert response.status_code == 200

    return [
        item for item in response.json()
        if item["ticket_id"] == ticket_id
    ]


def test_complete_activity_workflow(ticket):

    ticket_id = ticket["ticket_id"]

    engineer = {
        "user_id": user_id("meera"),
        "role": "engineer"
    }

    # Store simulated diagnostic evidence

    context = diagnostic_repository.get_context(
        ticket_id,
        engineer
    )

    results = diagnostic_repository.save_results(
        context,
        engineer,
        [
            {
                "test_name": "Employee access snapshot",
                "test_function": "employee_access_snapshot",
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
                        ]
                    }
                },
                "status": "COLLECTED",
                "error_message": None
            }
        ]
    )

    diagnostic_id = results[0]["diagnostic_id"]

    # Start investigation

    response = client.post(
        f"/tickets/{ticket_id}/investigation/start",
        headers=headers("meera")
    )

    assert response.status_code == 200

    # Confirm investigation

    response = client.post(
        f"/tickets/{ticket_id}/investigation/confirm",
        json={
            "root_cause": "Incorrect employee role assignment.",
            "contract_version_id": ticket[
                "provisional_contract_version_id"
            ],
            "diagnostic_id": diagnostic_id,
            "profile_key": "ACCESS"
        },
        headers=headers("meera")
    )

    assert response.status_code == 200

    # Record corrective action

    response = client.post(
        f"/tickets/{ticket_id}/corrective-actions",
        json={
            "action_description":
                "Restored the approved HR role."
        },
        headers=headers("meera")
    )

    assert response.status_code == 201

    action_id = response.json()["action"]["action_id"]

    # Verify complete audit history

    response = audit(ticket_id)

    assert response.status_code == 200

    events = response.json()

    assert [
        event["event_type"]
        for event in events
    ] == [
        "TICKET_CREATED",
        "TICKET_TRIAGED",
        "DIAGNOSTICS_COLLECTED",
        "INVESTIGATION_STARTED",
        "INVESTIGATION_CONFIRMED",
        "CORRECTIVE_ACTION_RECORDED"
    ]

    assert events[0]["actor_id"] == user_id("priya")

    assert events[1]["actor_type"] == "SYSTEM"
    assert events[1]["actor_id"] is None

    assert all(
        event["actor_id"] == user_id("meera")
        for event in events[2:]
    )

    assert events[2]["event_details"][
        "diagnostic_ids"
    ] == [diagnostic_id]

    assert events[-1]["event_details"][
        "action_id"
    ] == action_id

    assert events[-1]["event_details"][
        "status"
    ] == "PENDING_VERIFICATION"

    # Verify automatically generated notifications

    employee_notifications = notifications(
        "priya",
        ticket_id
    )

    engineer_notifications = notifications(
        "meera",
        ticket_id
    )

    assert len(employee_notifications) == 3
    assert len(engineer_notifications) == 1

    assert all(
        not item["is_read"]
        for item in employee_notifications
    )

    assert any(
        "submitted for verification" in item["message"]
        for item in employee_notifications
    )


def test_notification_ownership_and_read_status(ticket):

    ticket_id = ticket["ticket_id"]

    items = notifications("meera", ticket_id)

    assert len(items) == 1

    notification_id = items[0]["notification_id"]

    assert items[0]["is_read"] is False

    endpoint = (
        f"/notifications/{notification_id}/read"
    )

    # Another employee cannot view Meera's notification

    assert notifications("arun", ticket_id) == []

    # The owner can mark the notification as read

    response = client.patch(
        endpoint,
        headers=headers("meera")
    )

    assert response.status_code == 200
    assert response.json()["is_read"] is True

    # Repeated operations remain safe

    response = client.patch(
        endpoint,
        headers=headers("meera")
    )

    assert response.status_code == 200

    # Read notifications must not appear in unread results

    assert notifications(
        "meera",
        ticket_id,
        unread_only=True
    ) == []

    assert notifications(
        "meera",
        ticket_id
    )[0]["is_read"] is True


@pytest.mark.parametrize(
    "username",
    ["arun", "helpdesk_admin"]
)
def test_unauthorized_notification_update(ticket, username):

    ticket_id = ticket["ticket_id"]

    items = notifications("meera", ticket_id)

    assert len(items) == 1

    assert items[0]["is_read"] is False

    notification_id = items[0]["notification_id"]

    response = client.patch(
        f"/notifications/{notification_id}/read",
        headers=headers(username)
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "username,expected",
    [
        ("helpdesk_admin", 200),
        ("vikram", 404),
        ("priya", 403)
    ]
)
def test_audit_authorization(
    ticket,
    username,
    expected
):

    response = audit(
        ticket["ticket_id"],
        username
    )

    assert response.status_code == expected


def test_missing_authentication():

    assert client.get(
        "/notifications"
    ).status_code == 401

    assert client.patch(
        "/notifications/1/read"
    ).status_code == 401

    assert client.get(
        "/tickets/1/audit"
    ).status_code == 401


def test_invalid_submission_creates_no_activity(ticket):

    ticket_id = ticket["ticket_id"]

    before = audit(ticket_id).json()

    response = client.post(
        f"/tickets/{ticket_id}/corrective-actions",
        json={"action_description": ""},
        headers=headers("meera")
    )

    assert response.status_code == 422

    assert audit(ticket_id).json() == before


def test_administrator_classification_audit(db):

    payload = ticket_payload()

    cursor = db.cursor()

    try:

        cursor.execute(
            """
            INSERT INTO tickets (
                title,
                description,
                reported_by,
                asset_id,
                status,
                ticket_parameters
            )
            VALUES (%s, %s, %s, %s, 'OPEN', %s)
            """,
            (
                payload["title"],
                payload["description"],
                user_id("priya"),
                payload["asset_id"],
                "{}"
            )
        )

        ticket_id = cursor.lastrowid

    finally:
        cursor.close()

    response = client.post(
        f"/tickets/{ticket_id}/classify",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 200

    events = audit(
        ticket_id,
        "helpdesk_admin"
    ).json()

    assert len(events) == 2

    assert events[0]["event_type"] == (
        "CLASSIFICATION_REQUESTED"
    )

    assert events[0]["actor_id"] == (
        user_id("helpdesk_admin")
    )

    assert events[1]["event_type"] == (
        "TICKET_TRIAGED"
    )

    assert events[1]["actor_type"] == "SYSTEM"


def test_failed_notification_rolls_back_ticket(
    db,
    monkeypatch
):

    captured = {}

    def simulated_failure(
        cursor,
        recipient_id,
        ticket_id,
        message
    ):

        captured["ticket_id"] = ticket_id

        raise RuntimeError(
            "Simulated notification failure"
        )

    monkeypatch.setattr(
        activity_repository,
        "notify",
        simulated_failure
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated notification failure"
    ):

        client.post(
            "/tickets",
            json=ticket_payload(),
            headers=headers("priya")
        )

    ticket_id = captured["ticket_id"]

    cursor = db.cursor()

    try:

        for table in (
            "tickets",
            "audit_logs",
            "notifications"
        ):

            cursor.execute(
                f"""
                SELECT COUNT(*)
                FROM {table}
                WHERE ticket_id = %s
                """,
                (ticket_id,)
            )

            assert cursor.fetchone()[0] == 0

    finally:
        cursor.close()