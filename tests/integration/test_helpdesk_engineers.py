import pytest

from fastapi.testclient import TestClient

from helpdesk.main import app

from helpdesk.repositories.user_repository import (
    find_login_user
)

from helpdesk.repositories.engineer_repository import (
    list_categories
)

from helpdesk.services.auth_service import (
    create_access_token
)


client = TestClient(app)


EXPECTED_SPECIALIZATIONS = {
    "meera": {
        "ACCESS_PERMISSION",
        "APPLICATION_FAILURE"
    },
    "vikram": {
        "APPLICATION_FAILURE",
        "DATABASE_CONNECTIVITY"
    }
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


@pytest.fixture
def category_ids():

    return {
        category["category_code"]:
            category["category_id"]
        for category in list_categories()
    }


@pytest.mark.parametrize(
    "username",
    ["priya", "meera", "helpdesk_admin"]
)
def test_categories_available(username):

    response = client.get(
        "/incident-categories",
        headers=headers(username)
    )

    assert response.status_code == 200

    codes = {
        category["category_code"]
        for category in response.json()
    }

    assert codes == {
        "ACCESS_PERMISSION",
        "APPLICATION_FAILURE",
        "DATABASE_CONNECTIVITY"
    }


def test_engineer_specializations():

    response = client.get(
        "/engineers",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 200

    engineers = {
        engineer["username"]: {
            category["category_code"]
            for category in engineer["specializations"]
        }
        for engineer in response.json()
    }

    assert engineers == EXPECTED_SPECIALIZATIONS


@pytest.mark.parametrize(
    "category_code,expected",
    [
        ("ACCESS_PERMISSION", {"meera"}),
        ("APPLICATION_FAILURE", {"meera", "vikram"}),
        ("DATABASE_CONNECTIVITY", {"vikram"})
    ]
)
def test_eligible_engineers(
    category_ids,
    category_code,
    expected
):

    category_id = category_ids[category_code]

    response = client.get(
        f"/engineers/eligible/{category_id}",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 200

    actual = {
        engineer["username"]
        for engineer in response.json()
    }

    assert actual == expected


@pytest.mark.parametrize(
    "username",
    ["priya", "meera"]
)
@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/engineers"),
        ("GET", "/engineers/eligible/1"),
        ("PUT", "/engineers/3/specializations")
    ]
)
def test_non_admin_restrictions(
    username,
    method,
    path
):

    kwargs = {
        "headers": headers(username)
    }

    if method == "PUT":
        kwargs["json"] = {"category_ids": []}

    response = client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/incident-categories"),
        ("GET", "/engineers"),
        ("GET", "/engineers/eligible/1"),
        ("PUT", "/engineers/3/specializations")
    ]
)
def test_missing_authentication(method, path):

    kwargs = {}

    if method == "PUT":
        kwargs["json"] = {"category_ids": []}

    response = client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 401


def test_repeat_specialization_update(category_ids):

    payload = {
        "category_ids": [
            category_ids["ACCESS_PERMISSION"],
            category_ids["APPLICATION_FAILURE"]
        ]
    }

    endpoint = (
        f"/engineers/{user_id('meera')}/specializations"
    )

    for _ in range(2):

        response = client.put(
            endpoint,
            json=payload,
            headers=headers("helpdesk_admin")
        )

        assert response.status_code == 200

        actual = {
            category["category_code"]
            for category in response.json()["specializations"]
        }

        assert actual == EXPECTED_SPECIALIZATIONS["meera"]


@pytest.mark.parametrize(
    "username",
    ["priya", None]
)
def test_invalid_engineer(username):

    engineer_id = (
        user_id(username)
        if username
        else 2147483647
    )

    response = client.put(
        f"/engineers/{engineer_id}/specializations",
        json={"category_ids": []},
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


def test_unknown_category_update():

    admin_headers = headers("helpdesk_admin")

    before = client.get(
        "/engineers",
        headers=admin_headers
    )

    assert before.status_code == 200

    response = client.put(
        f"/engineers/{user_id('meera')}/specializations",
        json={
            "category_ids": [2147483647]
        },
        headers=admin_headers
    )

    assert response.status_code == 404

    after = client.get(
        "/engineers",
        headers=admin_headers
    )

    assert after.status_code == 200
    assert after.json() == before.json()


def test_unknown_eligibility_category():

    response = client.get(
        "/engineers/eligible/2147483647",
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "invalid_ids",
    [
        [1, 1],
        [0]
    ]
)
def test_invalid_specialization_input(invalid_ids):

    response = client.put(
        f"/engineers/{user_id('meera')}/specializations",
        json={"category_ids": invalid_ids},
        headers=headers("helpdesk_admin")
    )

    assert response.status_code == 422