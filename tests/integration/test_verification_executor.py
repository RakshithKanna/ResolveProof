import json

import httpx
import pytest

from fastapi.testclient import TestClient

from company_lab.main import app as company_app

from helpdesk.core.contract_catalog import (
    build_definition
)

from helpdesk.engines import verification_executor as executor

from helpdesk.engines.verification_engine import (
    VerificationConfigurationError
)


BASE_URL = "http://127.0.0.1:8001"


CATEGORIES = {
    "ACCESS_PERMISSION": [
        "access_policy",
        "resource_access_allowed",
        "forbidden_resource_denied",
        "anonymous_resource_denied"
    ],

    "APPLICATION_FAILURE": [
        "application_health",
        "resource_content_matches",
        "other_account_denied",
        "anonymous_resource_denied"
    ],

    "DATABASE_CONNECTIVITY": [
        "database_query",
        "database_security",
        "resource_content_matches",
        "other_account_denied",
        "anonymous_resource_denied"
    ]
}


PERMISSIONS = [
    "notices.read",
    "employees.read",
    "salary.read"
]


def verify(category, company_user_id=42):

    definition = build_definition(
        category,
        CATEGORIES[category]
    )

    available_parameters = {

        "company_user_id": company_user_id,

        "expected_role": "HR",

        "expected_permissions": PERMISSIONS.copy(),

        "authorized_account_alias": "priya",

        "unauthorized_account_alias": "arun",

        "resource_key": (
            "salary_records"
            if category == "ACCESS_PERMISSION"
            else "employee_records"
        ),

        "prohibited_resource_key": "system_settings",

        "expected_content": "Sample employee records."
    }

    parameters = {
        name: available_parameters[name]
        for name in definition["ticket_parameters"]
    }

    return executor.execute_verification(
        BASE_URL,
        category,
        definition,
        parameters
    )


@pytest.fixture
def simulate(monkeypatch):

    original_factory = executor.make_client

    diagnostic_key = "a" * 64

    fake_password = "temporary-test-password"

    monkeypatch.setattr(
        executor,
        "get_diagnostic_key",
        lambda: diagnostic_key
    )

    monkeypatch.setattr(
        executor,
        "get_account_credentials",
        lambda alias: (alias, fake_password)
    )

    def configure(mode="healthy"):

        def handler(request):

            path = request.url.path

            assert request.url.host == "127.0.0.1"
            assert request.url.port == 8001

            if path == "/auth/login":

                assert request.method == "POST"

                payload = json.loads(request.content)

                assert payload["password"] == fake_password

                if mode == "login_rejected":

                    return httpx.Response(401)

                return httpx.Response(
                    200,
                    json={
                        "access_token":
                            f"test-token-{payload['username']}",
                        "token_type": "bearer"
                    }
                )

            if path == "/auth/me":

                alias = request.headers[
                    "Authorization"
                ].removeprefix("Bearer test-token-")

                user_id = 42 if alias == "priya" else 41

                if mode == "wrong_identity" and alias == "priya":
                    user_id = 43

                return httpx.Response(
                    200,
                    json={
                        "user_id": user_id,
                        "username": alias
                    }
                )

            if path == "/health":

                return httpx.Response(
                    200,
                    json={
                        "service": "company_lab",
                        "status": "healthy"
                    }
                )

            if path.startswith("/diagnostics/"):

                assert request.headers.get(
                    "X-Diagnostic-Key"
                ) == diagnostic_key

            if path == "/diagnostics/users/42/access":

                role = "HR"

                permissions = PERMISSIONS.copy()

                if mode == "missing_access":

                    role = "Employee"

                    permissions = ["notices.read"]

                elif mode == "excessive_access":

                    role = "Admin"

                    permissions.append("settings.read")

                return httpx.Response(
                    200,
                    json={
                        "user_id": (
                            43
                            if mode == "wrong_diagnostic_identity"
                            else 42
                        ),

                        "username": "priya",

                        "role": role,

                        "is_active": True,

                        "effective_permissions": permissions,

                        "resource_access": [
                            {
                                "resource_key": "salary_records",
                                "required_permission": "salary.read",
                                "access_allowed":
                                    mode != "missing_access"
                            }
                        ]
                    }
                )

            if path == "/diagnostics/database":

                if mode == "database_unavailable":

                    return httpx.Response(503)

                if mode == "timeout":

                    raise httpx.ReadTimeout(
                        "Simulated timeout",
                        request=request
                    )

                privileges = [
                    "SELECT",
                    "INSERT",
                    "UPDATE",
                    "DELETE"
                ]

                if mode == "extra_privilege":
                    privileges.append("CREATE")

                account = (
                    "company_lab_demo@127.0.0.1"
                    if mode == "wrong_database_account"
                    else "company_lab_app@127.0.0.1"
                )

                return httpx.Response(
                    200,
                    json={
                        "connected": True,
                        "query_successful": True,
                        "database_account": account,
                        "database_name": "company_lab_db",
                        "employee_count": 3,
                        "schema_privileges": privileges
                    }
                )

            if path.startswith("/resources/"):

                resource = path.rsplit("/", 1)[1]

                authorization = request.headers.get(
                    "Authorization"
                )

                def resource_response(content):

                    return httpx.Response(
                        200,
                        json={
                            "resource_key": resource,
                            "content": content
                        }
                    )

                # Anonymous resource access

                if authorization is None:

                    assert "Cookie" not in request.headers

                    if mode == "anonymous_allowed":

                        return resource_response(
                            "Sample employee records."
                        )

                    return httpx.Response(401)

                alias = authorization.removeprefix(
                    "Bearer test-token-"
                )

                # Restricted employee account

                if alias == "arun":

                    if mode == "other_account_allowed":

                        return resource_response(
                            "Sample employee records."
                        )

                    return httpx.Response(403)

                assert alias == "priya"

                if mode == "authenticated_401":

                    return httpx.Response(401)

                if mode == "redirect":

                    return httpx.Response(
                        302,
                        headers={
                            "Location": "https://example.com"
                        }
                    )

                if resource == "system_settings":

                    if mode == "excessive_access":

                        return resource_response(
                            "Sample internal system configuration."
                        )

                    return httpx.Response(403)

                if (
                    resource == "salary_records"
                    and mode == "missing_access"
                ):

                    return httpx.Response(403)

                if mode == "invalid_response":

                    return httpx.Response(
                        200,
                        json={"message": "Invalid evidence"}
                    )

                if mode == "content_unavailable":

                    return httpx.Response(
                        503,
                        json={
                            "detail":
                                "Resource content unavailable"
                        }
                    )

                if mode == "incorrect_content":

                    return resource_response("   ")

                if resource == "employee_records":

                    return resource_response(
                        "Sample employee records."
                    )

                return resource_response(
                    "Sample salary information."
                )

            raise AssertionError(
                f"Unexpected endpoint: {path}"
            )

        transport = httpx.MockTransport(handler)

        monkeypatch.setattr(
            executor,
            "make_client",
            lambda: original_factory(
                transport=transport
            )
        )

    return configure


@pytest.mark.parametrize(
    "category",
    list(CATEGORIES)
)
def test_healthy_verification(simulate, category):

    simulate()

    report = verify(category)

    assert report["outcome"] == "PASSED"

    assert report["ticket_status"] == (
        "VERIFIED_RESOLVED"
    )

    assert len(report["results"]) == (
        len(CATEGORIES[category])
    )

    assert all(
        result["status"] == "PASSED"
        for result in report["results"]
    )

    serialized = json.dumps(report)

    assert "temporary-test-password" not in serialized
    assert "test-token-priya" not in serialized
    assert "test-token-arun" not in serialized
    assert "a" * 64 not in serialized


@pytest.mark.parametrize(
    "category,mode,check_name,expected",
    [
        (
            "ACCESS_PERMISSION",
            "missing_access",
            "resource_access_allowed",
            "FAILED"
        ),

        (
            "ACCESS_PERMISSION",
            "excessive_access",
            "forbidden_resource_denied",
            "FAILED"
        ),

        (
            "ACCESS_PERMISSION",
            "wrong_identity",
            "resource_access_allowed",
            "INCONCLUSIVE"
        ),

        (
            "ACCESS_PERMISSION",
            "wrong_diagnostic_identity",
            "access_policy",
            "INCONCLUSIVE"
        ),

        (
            "APPLICATION_FAILURE",
            "login_rejected",
            "resource_content_matches",
            "INCONCLUSIVE"
        ),

        (
            "APPLICATION_FAILURE",
            "authenticated_401",
            "resource_content_matches",
            "INCONCLUSIVE"
        ),

        (
            "APPLICATION_FAILURE",
            "anonymous_allowed",
            "anonymous_resource_denied",
            "FAILED"
        ),

        (
            "APPLICATION_FAILURE",
            "other_account_allowed",
            "other_account_denied",
            "FAILED"
        ),

        (
            "APPLICATION_FAILURE",
            "incorrect_content",
            "resource_content_matches",
            "FAILED"
        ),

        (
            "APPLICATION_FAILURE",
            "content_unavailable",
            "resource_content_matches",
            "FAILED"
        ),

        (
            "DATABASE_CONNECTIVITY",
            "extra_privilege",
            "database_security",
            "FAILED"
        ),

        (
            "DATABASE_CONNECTIVITY",
            "wrong_database_account",
            "database_security",
            "FAILED"
        ),

        (
            "DATABASE_CONNECTIVITY",
            "database_unavailable",
            "database_query",
            "INCONCLUSIVE"
        ),

        (
            "DATABASE_CONNECTIVITY",
            "timeout",
            "database_query",
            "INCONCLUSIVE"
        ),

        (
            "APPLICATION_FAILURE",
            "redirect",
            "resource_content_matches",
            "INCONCLUSIVE"
        ),

        (
            "APPLICATION_FAILURE",
            "invalid_response",
            "resource_content_matches",
            "INCONCLUSIVE"
        )
    ]
)
def test_unsuccessful_verification(
    simulate,
    category,
    mode,
    check_name,
    expected
):

    simulate(mode)

    report = verify(category)

    result = next(
        result
        for result in report["results"]
        if result["test_function"] == check_name
    )

    assert result["status"] == expected

    assert report["outcome"] == expected

    assert report["ticket_status"] != (
        "VERIFIED_RESOLVED"
    )

    assert len(report["results"]) == (
        len(CATEGORIES[category])
    )


def test_unapproved_target():

    with pytest.raises(
        VerificationConfigurationError
    ):

        executor.execute_checks(
            "https://example.com",
            []
        )


def test_missing_credentials(monkeypatch):

    monkeypatch.setattr(
        executor,
        "dotenv_values",
        lambda *args, **kwargs: {}
    )

    with pytest.raises(executor.CheckUnavailable):

        executor.get_account_credentials("priya")


# Actual Company Lab integration tests
#
# These execute the real Company Lab FastAPI application,
# authentication logic, authorization logic and MySQL queries.
#
# MockTransport only replaces the external network connection.
# It forwards requests to the actual Company Lab application.


@pytest.mark.parametrize(
    "category",
    list(CATEGORIES)
)
def test_actual_company_lab(
    monkeypatch,
    category
):

    original_factory = executor.make_client

    with TestClient(
        company_app,
        base_url=BASE_URL
    ) as company_client:

        def forward(request):

            response = company_client.request(
                request.method,
                request.url.path,
                headers=dict(request.headers),
                content=request.content,
                follow_redirects=False
            )

            return httpx.Response(
                response.status_code,
                content=response.content,
                headers=response.headers
            )

        transport = httpx.MockTransport(forward)

        monkeypatch.setattr(
            executor,
            "make_client",
            lambda: original_factory(
                transport=transport
            )
        )

        company_user_id = 42

        if category == "ACCESS_PERMISSION":

            username, password = (
                executor.get_account_credentials("priya")
            )

            login = company_client.post(
                "/auth/login",
                json={
                    "username": username,
                    "password": password
                }
            )

            assert login.status_code == 200, (
                "Check Priya's Company Lab credentials"
            )

            identity = company_client.get(
                "/auth/me",
                headers={
                    "Authorization":
                        f"Bearer {login.json()['access_token']}"
                }
            )

            assert identity.status_code == 200

            company_user_id = identity.json()["user_id"]

        report = verify(
            category,
            company_user_id
        )

        assert report["outcome"] == "PASSED", [
            {
                "check": result["test_function"],
                "status": result["status"],
                "error": result["error_message"]
            }

            for result in report["results"]

            if result["status"] != "PASSED"
        ]