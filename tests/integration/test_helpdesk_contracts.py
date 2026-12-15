import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.engineer_repository import (
    list_categories
)

from helpdesk.repositories.asset_repository import (
    list_assets
)

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)


def headers(username):

    user = find_login_user(username)

    assert user is not None

    token = create_access_token(user["user_id"])

    return {
        "Authorization": f"Bearer {token}"
    }


@pytest.fixture
def payload():

    categories = {
        item["category_code"]: item["category_id"]
        for item in list_categories()
    }

    asset = next(
        item
        for item in list_assets()
        if item["asset_name"] == "Company Lab"
    )

    return {
        "contract_code": "ACCESS_RECOVERY",
        "version_number": 3,
        "contract_name": "Access Permission Recovery",
        "category_id": categories["ACCESS_PERMISSION"],
        "asset_id": asset["asset_id"],
        "checks": [
            "access_policy",
            "resource_access_allowed",
            "forbidden_resource_denied",
            "anonymous_resource_denied"
        ]
    }


@pytest.mark.parametrize(
    "username",
    ["helpdesk_admin", "meera"]
)
def test_catalog_access(username):

    response = client.get(
        "/contracts/catalog",
        headers=headers(username)
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["supported_checks"]) == 9
    assert len(data["required_checks"]) == 3


@pytest.mark.parametrize(
    "code,version,expected_count",
    [
        ("ACCESS_RECOVERY", 1, 3),
        ("ACCESS_RECOVERY", 2, 4),
        ("APPLICATION_RECOVERY", 1, 4),
        ("DATABASE_RECOVERY", 1, 5)
    ]
)
def test_saved_contract(code, version, expected_count):

    response = client.get(
        "/contracts",
        headers=headers("meera")
    )

    assert response.status_code == 200

    contract = next(
        item
        for item in response.json()
        if item["contract_code"] == code
        and item["version_number"] == version
    )

    definition = contract["contract_definition"]

    tests = definition["tests"]

    assert definition["schema_version"] == 1
    assert len(tests) == expected_count

    assert all(
        item["is_mandatory"]
        for item in tests
    )

    assert {
        item["test_type"] for item in tests
    } == {"FUNCTIONAL", "SECURITY"}

    assert contract["approved_by"] == (
        find_login_user("helpdesk_admin")["user_id"]
    )

    detail = client.get(
        f"/contracts/{contract['contract_version_id']}",
        headers=headers("meera")
    )

    assert detail.status_code == 200
    assert detail.json() == contract


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/contracts"),
        ("GET", "/contracts/catalog"),
        ("GET", "/contracts/1"),
        ("POST", "/contracts")
    ]
)
def test_employee_forbidden(
    payload,
    method,
    path
):

    kwargs = {
        "headers": headers("priya")
    }

    if method == "POST":
        kwargs["json"] = payload

    response = client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 403


def test_missing_authentication():

    response = client.get("/contracts")

    assert response.status_code == 401


def test_duplicate_version(payload):

    payload["version_number"] = 2

    response = client.post(
        "/contracts",
        json=payload,
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 409


def test_skipped_version(payload):

    payload["version_number"] = 4

    response = client.post(
        "/contracts",
        json=payload,
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "checks",
    [
        ["resource_access_allowed"],
        ["access_policy", "access_policy"],
        ["unknown_verification_function"]
    ]
)
def test_invalid_checks(payload, checks):

    payload["checks"] = checks

    response = client.post(
        "/contracts",
        json=payload,
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field",
    ["asset_id", "category_id"]
)
def test_unknown_target(payload, field):

    payload[field] = 2147483647

    response = client.post(
        "/contracts",
        json=payload,
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


def test_missing_contract():

    response = client.get(
        "/contracts/2147483647",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


def test_contract_scope_cannot_change(payload):

    category = next(
        item
        for item in list_categories()
        if item["category_code"] == "APPLICATION_FAILURE"
    )

    payload["category_id"] = category["category_id"]

    response = client.post(
        "/contracts",
        json=payload,
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 409