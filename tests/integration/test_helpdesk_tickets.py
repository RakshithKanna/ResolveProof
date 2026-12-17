import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app
from helpdesk.core.database import get_connection

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.asset_repository import (
    list_assets
)

from helpdesk.repositories import ticket_repository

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
def payload():

    asset = next(
        item for item in list_assets()
        if item["asset_name"] == "Company Lab"
    )

    return {
        "title": "Cannot access salary records",
        "description": (
            "I am unable to access salary records. "
            "The application returns an access denied error."
        ),
        "asset_id": asset["asset_id"]
    }


@pytest.fixture
def saved_ticket():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT *
            FROM tickets
            WHERE title = %s
                AND reported_by = %s
            ORDER BY ticket_id DESC
            LIMIT 1
            """,
            (
                "Cannot access salary records",
                user_id("priya")
            )
        )

        ticket = cursor.fetchone()
        assert ticket is not None

        return ticket

    finally:
        cursor.close()
        connection.close()


def expected_visibility(username, ticket):

    if username == "helpdesk_admin":
        return True

    if username in ("priya", "arun"):
        return ticket["reported_by"] == user_id(username)

    if username == "meera":
        return (
            ticket["assigned_engineer_id"]
            == user_id(username)
        )

    return False


@pytest.mark.parametrize(
    "username",
    ["priya", "arun", "meera", "helpdesk_admin"]
)
def test_ticket_list_visibility(saved_ticket, username):

    response = client.get(
        "/tickets",
        params={"limit": 100},
        headers=headers(username)
    )

    assert response.status_code == 200

    ticket_ids = {
        ticket["ticket_id"]
        for ticket in response.json()
    }

    assert (
        saved_ticket["ticket_id"] in ticket_ids
    ) == expected_visibility(username, saved_ticket)


@pytest.mark.parametrize(
    "username",
    ["priya", "arun", "meera", "helpdesk_admin"]
)
def test_ticket_detail_visibility(saved_ticket, username):

    ticket_id = saved_ticket["ticket_id"]

    response = client.get(
        f"/tickets/{ticket_id}",
        headers=headers(username)
    )

    visible = expected_visibility(
        username,
        saved_ticket
    )

    assert response.status_code == (
        200 if visible else 404
    )

    if visible:

        data = response.json()

        assert data["ticket_id"] == ticket_id
        assert data["reported_by"] == user_id("priya")

        assert data["status"] == saved_ticket["status"]

        assert data["assigned_engineer_id"] == (
            saved_ticket["assigned_engineer_id"]
        )


@pytest.mark.parametrize(
    "username",
    ["meera", "helpdesk_admin"]
)
def test_creation_forbidden(username, payload):

    response = client.post(
        "/tickets",
        json=payload,
        headers=headers(username)
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/tickets"),
        ("GET", "/tickets/1"),
        ("POST", "/tickets")
    ]
)
def test_missing_authentication(method, path, payload):

    kwargs = {}

    if method == "POST":
        kwargs["json"] = payload

    response = client.request(method, path, **kwargs)

    assert response.status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"title": ""},
        {"description": "   "},
        {"status": "VERIFIED_RESOLVED"},
        {"reported_by": 999},
        {"assigned_engineer_id": 999}
    ]
)
def test_invalid_ticket_input(payload, changes):

    payload.update(changes)

    response = client.post(
        "/tickets",
        json=payload,
        headers=headers("priya")
    )

    assert response.status_code == 422


@pytest.mark.parametrize("scope", [
    {"kind": "RESOURCE", "resource_key": "outside_catalogue", "operation": "READ"},
    {"kind": "RESOURCE", "resource_key": "../salary_records", "operation": "READ"},
    {"kind": "RESOURCE", "resource_key": "salary_records", "operation": "EXPORT"},
    {"kind": "RESOURCE", "resource_key": "salary_records"},
    {"kind": "UNSUPPORTED", "resource_key": "employee_records"},
    {"kind": "UNKNOWN", "company_user_id": 42},
    {"kind": "UNKNOWN", "affected_mapping_id": 5},
    {"kind": "UNKNOWN", "revision": 1},
    {"kind": "UNKNOWN", "expected_permissions": ["salary.read"]},
])
def test_reject_invalid_scope(payload, scope):
    response = client.post(
        "/tickets", headers=headers("priya"), json={**payload, "incident_scope": scope}
    )
    assert response.status_code == 422


@pytest.mark.parametrize("username,expected", [
    (None, 401), ("meera", 403), ("helpdesk_admin", 403)
])
def test_scoped_report_requires_employee(payload, username, expected):
    response = client.post(
        "/tickets",
        headers=headers(username) if username else {},
        json={**payload, "incident_scope": {"kind": "UNKNOWN"}}
    )
    assert response.status_code == expected


def test_unknown_asset(payload):

    payload["asset_id"] = 2147483647

    response = client.post(
        "/tickets",
        json=payload,
        headers=headers("priya")
    )

    assert response.status_code == 404


def test_unknown_ticket():

    response = client.get(
        "/tickets/2147483647",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


def test_create_ticket_identity(
    monkeypatch,
    payload,
    saved_ticket
):

    expected_user = user_id("priya")

    def simulated_create(
        title,
        description,
        asset_id,
        reported_by,
        incident_scope
    ):

        assert incident_scope is None
        assert title == payload["title"]
        assert description == payload["description"]
        assert asset_id == payload["asset_id"]
        assert reported_by == expected_user

        return {
            **saved_ticket,
            "incident_scope": None,
            "reported_by": reported_by
        }

    monkeypatch.setattr(
        ticket_repository,
        "create_ticket",
        simulated_create
    )

    response = client.post(
        "/tickets",
        json=payload,
        headers=headers("priya")
    )

    assert response.status_code == 201

    assert response.json()["reported_by"] == (
        expected_user
    )
