"""Run on isolated Helpdesk + Lab fixtures after migration 002 and its grants."""

import json
from uuid import uuid4

import httpx
import mysql.connector
import pytest
from fastapi.testclient import TestClient

from company_lab.database import get_connection as lab_connection
from company_lab.main import app as lab
from helpdesk.core.database import get_connection
from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.engines import diagnostic_engine as engine
from helpdesk.main import app
from helpdesk.repositories import identity_repository as repo
from helpdesk.repositories.user_repository import find_login_user
from helpdesk.services.auth_service import create_access_token


URL = "/identity-mappings"


def user(name):
    return find_login_user(name)["user_id"]


def headers(name):
    return {"Authorization": "Bearer " + create_access_token(user(name))}


@pytest.fixture
def admin():
    with TestClient(app, headers=headers("helpdesk_admin")) as client:
        yield client


@pytest.fixture
def db(monkeypatch):
    connection = get_connection()

    class UnitOfWork:
        def cursor(self, **kwargs):
            return connection.cursor(**kwargs)

        def commit(self):
            pass

        def rollback(self):
            with connection.cursor() as cursor:
                cursor.execute("ROLLBACK TO SAVEPOINT mapping_request")

        def close(self):
            pass

    def begin():
        with connection.cursor() as cursor:
            cursor.execute("SAVEPOINT mapping_request")
        return UnitOfWork()

    try:
        connection.start_transaction()
        monkeypatch.setattr(repo, "get_connection", begin)
        with connection.cursor(dictionary=True, buffered=True) as cursor:
            yield cursor
    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def payload(db):
    db.execute("INSERT INTO assets(asset_name, base_url) VALUES (%s, %s)",
               (uuid4().hex, APPROVED_BASE_URL))
    return {"employee_id": user("priya"), "asset_id": db.lastrowid, "target_user_id": 98765}


@pytest.fixture
def target(monkeypatch, payload):
    account = {
        "user_id": payload["target_user_id"], "username": "priya", "role": "HR",
        "is_active": True, "effective_permissions": [], "resource_access": []
    }

    def respond(request):
        assert request.url == APPROVED_BASE_URL + "/diagnostics/users/98765/access"
        assert request.headers.get("X-Diagnostic-Key")
        return httpx.Response(200, json=account)

    transport(monkeypatch, respond)
    return account


def transport(monkeypatch, respond):
    factory = engine.make_client
    monkeypatch.setattr(engine, "make_client", lambda: factory(httpx.MockTransport(respond)))


def resolve(admin, payload):
    return admin.get(URL + "/resolve", params={
        "employee_id": payload["employee_id"], "asset_id": payload["asset_id"]
    })


def test_actual_lab_and_mapping_history(admin, db, payload, monkeypatch):
    with lab_connection() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT user_id FROM lab_users WHERE username = 'priya'")
        payload["target_user_id"] = cursor.fetchone()[0]

    def forward(request):
        with TestClient(lab) as client:
            response = client.get(request.url.path, headers=dict(request.headers))
        return httpx.Response(response.status_code, content=response.content)

    transport(monkeypatch, forward)
    assert resolve(admin, payload).status_code == 404
    employees = admin.get(URL + "/employees").json()
    assert "priya" in {e["username"] for e in employees}
    assert all(set(e) == {"user_id", "username", "full_name"} for e in employees)
    assert not {"meera", "helpdesk_admin"} & {e["username"] for e in employees}
    created = admin.post(URL, json=payload)
    assert created.status_code == 201
    assert created.headers["cache-control"] == "no-store"
    row = created.json()
    assert row["target_username"] == "priya"
    assert row["created_by"] == user("helpdesk_admin")
    assert row["deactivated_at"] is None
    assert set(row) == set(payload) | {
        "target_username", "mapping_id", "created_at", "created_by",
        "deactivated_at", "deactivated_by"
    }
    assert resolve(admin, payload).json() == row
    assert admin.post(URL, json=payload).status_code == 409
    path = f"{URL}/{row['mapping_id']}/deactivate"
    retired = admin.post(path).json()
    assert retired["deactivated_by"] == row["created_by"]
    assert retired["deactivated_at"]
    assert admin.post(path).status_code == 409
    assert resolve(admin, payload).json()["detail"] == "Mapping is inactive"
    replacement = admin.post(URL, json=payload).json()
    assert replacement["mapping_id"] != row["mapping_id"]
    assert resolve(admin, payload).json() == replacement
    assert admin.get(URL + "?limit=2").json() == [replacement, retired]
    db.execute("""
        SELECT actor_id, ticket_id, event_type, event_details FROM audit_logs
        WHERE event_source = 'employee_identity_mappings'
        ORDER BY audit_id DESC LIMIT 3
    """)
    events = db.fetchall()
    assert [e["event_type"] for e in events] == [
        "IDENTITY_MAPPING_CREATED", "IDENTITY_MAPPING_DEACTIVATED", "IDENTITY_MAPPING_CREATED"
    ]
    for event, mapping in zip(events, (replacement, retired, row)):
        assert event["actor_id"] == row["created_by"]
        assert event["ticket_id"] is None
        assert json.loads(event["event_details"]) == {**payload, "mapping_id": mapping["mapping_id"]}


@pytest.mark.parametrize("name,code", [(None, 401), ("priya", 403), ("meera", 403)])
def test_admin_only(name, code, payload):
    with TestClient(app, headers=headers(name) if name else {}) as client:
        assert client.get(URL).status_code == code
        assert client.get(URL + "/employees").status_code == code
        assert resolve(client, payload).status_code == code
        assert client.post(URL, json=payload).status_code == code
        assert client.post(URL + "/1/deactivate").status_code == code


@pytest.mark.parametrize("extra", [
    {"target_user_id": True}, {"employee_id": "1"}, {"asset_id": 0},
    {"target_username": "priya"}, {"created_by": 1}, {"password": "unused"},
    {"base_url": "https://example.invalid"}, {"target_user_id": 2147483648}
])
def test_strict_request(admin, payload, extra):
    assert admin.post(URL, json={**payload, **extra}).status_code == 422


@pytest.mark.parametrize("invalid", ["employee", "role", "asset", "origin"])
def test_invalid_context_never_contacts_lab(admin, db, payload, invalid, monkeypatch):
    monkeypatch.setattr(engine, "make_client", lambda: pytest.fail("Unexpected Lab request"))
    if invalid == "employee":
        db.execute("UPDATE users SET is_active = FALSE WHERE user_id = %s", (payload["employee_id"],))
    elif invalid == "role":
        payload["employee_id"] = user("meera")
    elif invalid == "asset":
        db.execute("UPDATE assets SET is_active = FALSE WHERE asset_id = %s", (payload["asset_id"],))
    else:
        db.execute("UPDATE assets SET base_url = 'https://example.invalid' WHERE asset_id = %s",
                   (payload["asset_id"],))
    assert admin.post(URL, json=payload).status_code == 422


@pytest.mark.parametrize("change,code", [
    ({"is_active": False}, 422), ({"username": "arun"}, 422),
    ({"user_id": 1}, 503), ({"is_active": "true"}, 503)
])
def test_stale_target_fails_closed(admin, payload, target, change, code):
    assert admin.post(URL, json=payload).status_code == 201
    target.update(change)
    assert resolve(admin, payload).status_code == code
    assert admin.post(URL, json=payload).status_code == code


@pytest.mark.parametrize("status", [404, 401, 302, 500, 200, None])
def test_no_unverified_mapping(admin, payload, monkeypatch, status):
    def respond(request):
        if status is None:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(status, text="invalid response")

    transport(monkeypatch, respond)
    assert admin.post(URL, json=payload).status_code == (422 if status == 404 else 503)
    assert resolve(admin, payload).status_code == 404


def test_application_and_target_uniqueness(admin, db, payload, target):
    assert admin.post(URL, json=payload).status_code == 201
    db.execute("INSERT INTO assets(asset_name, base_url) VALUES (%s, %s)",
               (uuid4().hex, APPROVED_BASE_URL))
    alias = {**payload, "asset_id": db.lastrowid}
    assert resolve(admin, alias).status_code == 404
    assert admin.post(URL, json=alias).status_code == 409
    target["username"] = "arun"
    assert admin.post(URL, json={**payload, "employee_id": user("arun")}).status_code == 409


def test_mapping_and_audit_are_atomic(admin, db, payload, target, monkeypatch):
    def fail(*args):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(repo, "record_event", fail)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        admin.post(URL, json=payload)
    assert resolve(admin, payload).status_code == 404


def test_database_rejects_incomplete_retirement(admin, db, payload, target):
    row = admin.post(URL, json=payload).json()
    with pytest.raises(mysql.connector.Error) as error:
        db.execute("UPDATE employee_identity_mappings SET deactivated_by = %s WHERE mapping_id = %s",
                   (row["created_by"], row["mapping_id"]))
    assert error.value.errno == 3819


def test_admin_can_retire_even_when_lab_is_offline(admin, payload, target, monkeypatch):
    row = admin.post(URL, json=payload).json()
    monkeypatch.setattr(engine, "make_client", lambda: pytest.fail("Unexpected Lab request"))
    assert admin.post(f"{URL}/{row['mapping_id']}/deactivate").status_code == 200
    assert resolve(admin, payload).status_code == 409


def test_changed_asset_during_creation(admin, db, payload, monkeypatch):
    def change_asset(origin, target_id, name):
        db.execute("UPDATE assets SET is_active = FALSE WHERE asset_id = %s", (payload["asset_id"],))
        return name

    monkeypatch.setattr(repo, "validate_identity", change_asset)
    assert admin.post(URL, json=payload).status_code == 422
    db.execute("SELECT mapping_id FROM employee_identity_mappings WHERE asset_id = %s",
               (payload["asset_id"],))
    assert db.fetchall() == []


def test_retired_while_revalidating(admin, payload, target, monkeypatch):
    row = admin.post(URL, json=payload).json()

    def retire(origin, target_id, name):
        repo.deactivate_mapping(row["mapping_id"], row["created_by"])
        return name

    monkeypatch.setattr(repo, "validate_identity", retire)
    assert resolve(admin, payload).status_code == 409


def test_missing_diagnostic_configuration(admin, payload, monkeypatch):
    def missing():
        raise engine.DiagnosticConfigurationError("Invalid key")

    monkeypatch.setattr(engine, "get_diagnostic_key", missing)
    response = admin.post(URL, json=payload)
    assert response.status_code == 503
    assert response.json()["detail"] == "Identity validation unavailable"
    assert resolve(admin, payload).status_code == 404


@pytest.mark.parametrize("statement", [
    "DELETE FROM employee_identity_mappings WHERE mapping_id = -1",
    "UPDATE employee_identity_mappings SET target_user_id = 1 WHERE mapping_id = -1"
])
def test_runtime_cannot_delete_or_rewrite_identity(db, statement):
    with pytest.raises(mysql.connector.Error) as error:
        db.execute(statement)
    assert error.value.errno in (1142, 1143)
