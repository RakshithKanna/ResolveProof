import json

import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app
from helpdesk.core.database import get_connection

from helpdesk.repositories import ticket_repository

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.engineer_repository import (
    list_categories
)

from helpdesk.repositories.contract_repository import (
    get_contract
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

    return {
        "Authorization": f"Bearer {token}"
    }


@pytest.fixture
def category_ids():

    return {
        category["category_code"]:
            category["category_id"]
        for category in list_categories()
    }


@pytest.fixture
def asset_id():

    return next(
        item["asset_id"]
        for item in list_assets()
        if item["asset_name"] == "Company Lab"
    )


@pytest.fixture
def demo_ticket(rollback_connection, asset_id):

    # Exercise real triage in the same transaction as the ticket API calls.
    created = ticket_repository.create_ticket(
        title="Cannot access salary records",
        description="Access denied to salary records.",
        asset_id=asset_id,
        reported_by=user_id("priya")
    )

    cursor = rollback_connection.cursor(dictionary=True)

    try:

        cursor.execute(
            "SELECT * FROM tickets WHERE ticket_id = %s",
            (created["ticket_id"],)
        )

        ticket = cursor.fetchone()
        assert ticket is not None

        return ticket

    finally:
        cursor.close()


class TemporaryConnection:

    def __init__(self, connection):
        self.connection = connection

    def __getattr__(self, name):
        return getattr(self.connection, name)

    def commit(self):
        # Defer permanent database changes during tests
        pass

    def close(self):
        # The fixture handles connection cleanup
        pass


@pytest.fixture
def rollback_connection(monkeypatch):

    connection = get_connection()
    connection.autocommit = False

    wrapper = TemporaryConnection(connection)

    monkeypatch.setattr(
        ticket_repository,
        "get_connection",
        lambda: wrapper
    )

    try:
        yield connection

    finally:
        connection.rollback()
        connection.close()


def test_existing_ticket_triaged(
    demo_ticket,
    category_ids
):

    assert demo_ticket["status"] == "ASSIGNED"

    assert demo_ticket["suggested_category_id"] == (
        category_ids["ACCESS_PERMISSION"]
    )

    assert demo_ticket["assigned_engineer_id"] == (
        user_id("meera")
    )

    assert demo_ticket["confirmed_category_id"] is None
    assert demo_ticket["confirmed_contract_version_id"] is None

    contract = get_contract(
        demo_ticket["provisional_contract_version_id"]
    )

    assert contract["contract_code"] == "ACCESS_RECOVERY"
    assert contract["version_number"] == 2


@pytest.mark.parametrize(
    "username,expected",
    [
        ("meera", 200),
        ("vikram", 404),
        ("arun", 404)
    ]
)
def test_assigned_ticket_visibility(
    demo_ticket,
    username,
    expected
):

    response = client.get(
        f"/tickets/{demo_ticket['ticket_id']}",
        headers=headers(username)
    )

    assert response.status_code == expected


def test_assigned_ticket_cannot_be_reclassified(
    demo_ticket
):

    response = client.post(
        f"/tickets/{demo_ticket['ticket_id']}/classify",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "username",
    ["priya", "meera"]
)
def test_classification_admin_only(
    demo_ticket,
    username
):

    response = client.post(
        f"/tickets/{demo_ticket['ticket_id']}/classify",
        headers=headers(username)
    )

    assert response.status_code == 403


def test_classify_unknown_ticket():

    response = client.post(
        "/tickets/2147483647/classify",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "description,category,contract_code",
    [
        (
            "Database connection failed",
            "DATABASE_CONNECTIVITY",
            "DATABASE_RECOVERY"
        ),
        (
            "Application crashed",
            "APPLICATION_FAILURE",
            "APPLICATION_RECOVERY"
        ),
        (
            "Access denied and database timeout",
            None,
            None
        ),
        (
            "Something is not working",
            None,
            None
        )
    ]
)
def test_automatic_triage(
    rollback_connection,
    category_ids,
    asset_id,
    description,
    category,
    contract_code
):

    expected_engineer = None

    if category == "DATABASE_CONNECTIVITY":
        expected_engineer = user_id("vikram")

    elif category == "APPLICATION_FAILURE":

        engineers = [
            user_id("meera"),
            user_id("vikram")
        ]

        cursor = rollback_connection.cursor()

        try:
            cursor.execute(
                """
                SELECT
                    assigned_engineer_id,
                    COUNT(*)
                FROM tickets
                WHERE status NOT IN (
                    'VERIFIED_RESOLVED',
                    'MANUALLY_RESOLVED'
                )
                GROUP BY assigned_engineer_id
                """
            )

            workloads = dict(cursor.fetchall())

        finally:
            cursor.close()

        expected_engineer = min(
            engineers,
            key=lambda engineer_id: (
                workloads.get(engineer_id, 0),
                engineer_id
            )
        )

    response = client.post(
        "/tickets",
        json={
            "title": "Temporary integration test",
            "description": description,
            "asset_id": asset_id
        },
        headers=headers("arun")
    )

    assert response.status_code == 201

    ticket = response.json()

    assert ticket["reported_by"] == user_id("arun")

    assert ticket["suggested_category_id"] == (
        category_ids[category] if category else None
    )

    assert ticket["assigned_engineer_id"] == (
        expected_engineer
    )

    if category is None:

        assert ticket["status"] == "OPEN"

        assert (
            ticket["provisional_contract_version_id"]
            is None
        )

    else:

        assert ticket["status"] == "ASSIGNED"

        contract = get_contract(
            ticket["provisional_contract_version_id"]
        )

        assert contract["contract_code"] == contract_code
        assert contract["version_number"] == 1

    assert ticket["confirmed_category_id"] is None
    assert ticket["confirmed_contract_version_id"] is None

    # Verify the actual database row
    cursor = rollback_connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT
                status,
                suggested_category_id,
                assigned_engineer_id,
                provisional_contract_version_id
            FROM tickets
            WHERE ticket_id = %s
            """,
            (ticket["ticket_id"],)
        )

        stored = cursor.fetchone()

        assert stored is not None

        for key in stored:
            assert stored[key] == ticket[key]

    finally:
        cursor.close()


def test_no_eligible_engineer(
    rollback_connection,
    asset_id,
    category_ids
):

    cursor = rollback_connection.cursor()

    try:

        # Temporarily deactivate Vikram inside the test
        cursor.execute(
            """
            UPDATE users
            SET is_active = FALSE
            WHERE user_id = %s
            """,
            (user_id("vikram"),)
        )

    finally:
        cursor.close()

    response = client.post(
        "/tickets",
        json={
            "title": "Temporary database incident",
            "description": "Database timeout",
            "asset_id": asset_id
        },
        headers=headers("arun")
    )

    assert response.status_code == 201

    ticket = response.json()

    assert ticket["suggested_category_id"] == (
        category_ids["DATABASE_CONNECTIVITY"]
    )

    assert ticket["assigned_engineer_id"] is None

    assert ticket["provisional_contract_version_id"] is not None

    assert ticket["status"] == "OPEN"


def test_classify_existing_open_ticket(
    rollback_connection,
    asset_id,
    category_ids
):

    cursor = rollback_connection.cursor()

    try:

        # Simulate a ticket created before Step 7.7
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
                "Temporary legacy incident",
                "Permission denied",
                user_id("priya"),
                asset_id,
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

    ticket = response.json()

    # This legacy row was inserted without any scope fields.
    assert ticket["incident_scope"] is None
    assert ticket["status"] == "ASSIGNED"

    assert ticket["assigned_engineer_id"] == (
        user_id("meera")
    )

    assert ticket["suggested_category_id"] == (
        category_ids["ACCESS_PERMISSION"]
    )


@pytest.mark.parametrize("scope", [
    {"kind": "RESOURCE", "resource_key": "company_notices", "operation": "READ"},
    {"kind": "UNKNOWN"},
    {"kind": "UNSUPPORTED"},
    None,  # Unchanged V1.0 request
])
def test_scope_survives_triage(rollback_connection, asset_id, category_ids, scope):
    payload = {
        "asset_id": asset_id,
        "title": "Cannot view notices",
        "description": "Access denied when opening notices."
    }
    if scope is not None:
        payload["incident_scope"] = scope
    response = client.post("/tickets", json=payload, headers=headers("priya"))
    assert response.status_code == 201
    ticket = response.json()
    ticket_id = ticket["ticket_id"]
    expected = None if scope is None else {
        "resource_key": None, "operation": None, **scope, "revision": 1
    }
    assert ticket["incident_scope"] == expected
    assert ticket["reported_by"] == user_id("priya")
    assert ticket["status"] == "ASSIGNED"
    assert ticket["assigned_engineer_id"] == user_id("meera")
    assert ticket["suggested_category_id"] == category_ids["ACCESS_PERMISSION"]
    assert ticket["description"] == payload["description"]

    with rollback_connection.cursor(dictionary=True) as cursor:
        cursor.execute(
            """SELECT affected_resource_key, affected_operation, incident_scope,
                      scope_revision, ticket_parameters, event_details
               FROM tickets JOIN audit_logs USING (ticket_id)
               WHERE ticket_id = %s AND event_type = 'TICKET_CREATED'""",
            (ticket_id,)
        )
        row = cursor.fetchone()
        assert row["scope_revision"] == (1 if scope else 0)
        assert row["affected_resource_key"] == (scope or {}).get("resource_key")
        assert row["affected_operation"] == (scope or {}).get("operation")
        assert json.loads(row["ticket_parameters"]) == {}
        if scope:
            assert json.loads(row["incident_scope"]) == {
                "resource_key": None, "operation": None, **scope
            }
        else:
            assert row["incident_scope"] is None
        assert json.loads(row["event_details"]).get("incident_scope") == expected

    for username in ("priya", "meera", "helpdesk_admin", "arun", "vikram"):
        auth = headers(username)
        detail = client.get(f"/tickets/{ticket_id}", headers=auth)
        listing = client.get("/tickets", headers=auth)
        assert listing.status_code == 200
        matches = [item for item in listing.json() if item["ticket_id"] == ticket_id]
        if username in ("arun", "vikram"):
            assert detail.status_code == 404
            assert not matches
        else:
            assert detail.status_code == 200
            assert detail.json() == ticket
            assert matches == [ticket]


def test_scope_survives_reclassification(rollback_connection, asset_id):
    response = client.post("/tickets", headers=headers("priya"), json={
        "asset_id": asset_id,
        "title": "Unexpected screen",
        "description": "A blank page appears.",
        "incident_scope": {"kind": "UNSUPPORTED"}
    })
    assert response.status_code == 201
    ticket = response.json()
    assert ticket["status"] == "OPEN"
    result = client.post(
        f"/tickets/{ticket['ticket_id']}/classify", headers=headers("helpdesk_admin")
    )
    assert result.status_code == 200
    assert result.json()["incident_scope"] == ticket["incident_scope"]


def test_resource_must_belong_to_locked_asset(rollback_connection, asset_id):
    with rollback_connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM tickets")
        before = cursor.fetchone()
        cursor.execute(
            "UPDATE assets SET base_url = %s WHERE asset_id = %s",
            ("https://example.invalid", asset_id)
        )
        response = client.post("/tickets", headers=headers("priya"), json={
            "asset_id": asset_id, "title": "Problem", "description": "Read failed",
            "incident_scope": {
                "kind": "RESOURCE", "resource_key": "salary_records", "operation": "READ"
            }
        })
        assert response.status_code == 422
        cursor.execute("SELECT COUNT(*) FROM tickets")
        assert cursor.fetchone() == before
