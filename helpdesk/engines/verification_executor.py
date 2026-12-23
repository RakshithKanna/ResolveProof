import httpx

from dotenv import dotenv_values

from helpdesk.core.resource_catalog import APPROVED_BASE_URL, supports_operation
from helpdesk.engines.diagnostic_engine import (
    ENV_PATH,
    get_diagnostic_key,
    DiagnosticConfigurationError
)

from helpdesk.schemas.diagnostic import (
    ApplicationHealth,
    DatabaseEvidence,
    EmployeeAccessEvidence
)

from helpdesk.engines.verification_engine import (
    VerificationConfigurationError,
    prepare_checks,
    evaluate_check,
    decide_outcome
)


ACCOUNT_KEYS = {
    "priya": "COMPANY_TEST_PRIYA_PASSWORD",
    "arun": "COMPANY_TEST_ARUN_PASSWORD"
}


class CheckUnavailable(ValueError):
    pass


def get_account_credentials(alias):

    key = ACCOUNT_KEYS.get(alias)

    if key is None:

        raise CheckUnavailable(
            "Unsupported test account"
        )

    password = dotenv_values(
        ENV_PATH,
        interpolate=False
    ).get(key)

    if not password:

        raise CheckUnavailable(
            "Test-account credentials unavailable"
        )

    return alias, password


def make_client(transport=None):

    return httpx.Client(
        timeout=5.0,
        follow_redirects=False,
        trust_env=False,
        transport=transport
    )


def request(client, method, base_url, path, **kwargs):

    # Prevent authentication through retained session cookies
    client.cookies.clear()

    return client.request(
        method,
        base_url + path,
        **kwargs
    )


def read_json(response):

    try:

        data = response.json()

    except ValueError:

        raise CheckUnavailable(
            "Invalid JSON response"
        )

    if not isinstance(data, dict):

        raise CheckUnavailable(
            "Unexpected response format"
        )

    return data


def login_account(
    client,
    base_url,
    alias,
    expected_user_id=None
):

    username, password = get_account_credentials(alias)

    response = request(
        client,
        "POST",
        base_url,
        "/auth/login",
        json={
            "username": username,
            "password": password
        }
    )

    if response.status_code != 200:

        raise CheckUnavailable(
            "Test-account authentication unsuccessful"
        )

    data = read_json(response)

    token = data.get("access_token")

    token_type = data.get("token_type")

    if (
        not isinstance(token, str)
        or not token
        or not isinstance(token_type, str)
        or token_type.lower() != "bearer"
    ):

        raise CheckUnavailable(
            "Invalid authentication response"
        )

    headers = {
        "Authorization": f"Bearer {token}"
    }

    # Confirm which account was actually authenticated
    response = request(
        client,
        "GET",
        base_url,
        "/auth/me",
        headers=headers
    )

    if response.status_code != 200:

        raise CheckUnavailable(
            "Unable to confirm test-account identity"
        )

    identity = read_json(response)

    user_id = identity.get("user_id")

    if (
        identity.get("username") != username
        or type(user_id) is not int
        or user_id <= 0
    ):

        raise CheckUnavailable(
            "Authenticated account identity mismatch"
        )

    if (
        expected_user_id is not None
        and user_id != expected_user_id
    ):

        raise CheckUnavailable(
            "Authenticated employee ID mismatch"
        )

    return headers


def diagnostic_request(
    client,
    base_url,
    path,
    response_model
):

    response = request(
        client,
        "GET",
        base_url,
        path,
        headers={
            "X-Diagnostic-Key": get_diagnostic_key()
        }
    )

    if response.status_code != 200:

        raise CheckUnavailable(
            f"Diagnostic endpoint returned HTTP "
            f"{response.status_code}"
        )

    try:

        return response_model.model_validate(
            read_json(response)
        ).model_dump()

    except ValueError:

        raise CheckUnavailable(
            "Invalid diagnostic evidence"
        )


def access_policy(client, base_url, check):

    user_id = check["parameters"]["user_id"]

    evidence = diagnostic_request(
        client,
        base_url,
        f"/diagnostics/users/{user_id}/access",
        EmployeeAccessEvidence
    )

    if evidence["user_id"] != user_id:

        raise CheckUnavailable(
            "Diagnostic employee identity mismatch"
        )

    return evaluate_check(
        check,
        {
            "username": evidence["username"],
            "is_active": evidence["is_active"],
            "role": evidence["role"],
            "effective_permissions":
                evidence["effective_permissions"]
        }
    )


def failed_resource_check(check, status_code):

    result = evaluate_check(
        check,
        {"status_code": status_code}
    )

    # A definitive HTTP status mismatch is sufficient
    # to reject this resource check, even when the
    # resource content could not be obtained.

    result["status"] = "FAILED"

    result["error_message"] = (
        f"Unexpected resource response: HTTP {status_code}"
    )

    return result


def resource_check(client, base_url, check):

    parameters = check["parameters"]

    function = check["test_function"]

    resource_key = parameters["resource_key"]

    if not supports_operation(base_url, resource_key, "READ"):

        raise CheckUnavailable(
            "Unsupported resource key"
        )

    headers = {}

    if function != "anonymous_resource_denied":

        headers = login_account(
            client,
            base_url,
            parameters["account_alias"],
            parameters.get("user_id")
        )

    response = request(
        client,
        "GET",
        base_url,
        f"/resources/{resource_key}",
        headers=headers
    )

    status_code = response.status_code

    expected_status = check[
        "expected_result"
    ]["status_code"]

    actual = {
        "status_code": status_code
    }

    if status_code == 200:

        data = read_json(response)

        content = data.get("content")

        if not isinstance(content, str):

            raise CheckUnavailable(
                "Invalid resource response"
            )

        if (
            "resource_key" in data
            and data["resource_key"] != resource_key
        ):

            raise CheckUnavailable(
                "Resource identity mismatch"
            )

        actual["resource_key"] = data.get("resource_key")
        actual["content"] = content

        return evaluate_check(check, actual)

    # A previously authenticated request returning 401
    # does not prove that authorization works correctly.

    if status_code == 401 and headers:

        raise CheckUnavailable(
            "Authenticated session was rejected"
        )

    if status_code in (401, 403):

        if status_code != expected_status:

            return failed_resource_check(
                check,
                status_code
            )

        return evaluate_check(check, actual)

    # Company Lab explicitly reports unavailable
    # content when the application resource is broken.

    if status_code == 503 and expected_status == 200:

        data = read_json(response)

        if data.get("detail") == "Resource content unavailable":

            return failed_resource_check(
                check,
                status_code
            )

    # Unknown failures, redirects and other HTTP errors
    # do not establish successful authorization.

    raise CheckUnavailable(
        f"Resource endpoint returned HTTP {status_code}"
    )


def application_health(client, base_url, check):

    response = request(
        client,
        "GET",
        base_url,
        "/health"
    )

    if response.status_code != 200:

        raise CheckUnavailable(
            "Application health endpoint unavailable"
        )

    try:

        evidence = ApplicationHealth.model_validate(
            read_json(response)
        ).model_dump()

    except ValueError:

        raise CheckUnavailable(
            "Invalid application health response"
        )

    return evaluate_check(
        check,
        {
            "status_code": response.status_code,
            "service": evidence["service"]
        }
    )


def database_check(client, base_url, check):

    evidence = diagnostic_request(
        client,
        base_url,
        "/diagnostics/database",
        DatabaseEvidence
    )

    if check["test_function"] == "database_query":

        actual = {
            "connected": evidence["connected"],
            "query_successful":
                evidence["query_successful"],
            "database_name":
                evidence["database_name"]
        }

    else:

        account = evidence["database_account"]

        username, separator, host = account.rpartition("@")

        if not separator or not username or not host:

            raise CheckUnavailable(
                "Invalid database account evidence"
            )

        actual = {
            "account_username": username,
            "schema_privileges":
                evidence["schema_privileges"]
        }

    return evaluate_check(check, actual)


CHECK_HANDLERS = {
    "access_policy": access_policy,

    "resource_access_allowed": resource_check,

    "forbidden_resource_denied": resource_check,

    "anonymous_resource_denied": resource_check,

    "resource_content_matches": resource_check,

    "other_account_denied": resource_check,

    "application_health": application_health,

    "database_query": database_check,

    "database_security": database_check
}


def execute_check(client, base_url, check):

    handler = CHECK_HANDLERS.get(
        check["test_function"]
    )

    if handler is None:

        return evaluate_check(
            check,
            error_message="Unsupported verification function"
        )

    try:

        return handler(
            client,
            base_url,
            check
        )

    except httpx.TimeoutException:

        return evaluate_check(
            check,
            error_message="Verification request timed out"
        )

    except httpx.RequestError:

        return evaluate_check(
            check,
            error_message="Target application unavailable"
        )

    except DiagnosticConfigurationError:

        return evaluate_check(
            check,
            error_message="Diagnostic configuration unavailable"
        )

    except CheckUnavailable as error:

        return evaluate_check(
            check,
            error_message=str(error)
        )


def execute_checks(base_url, checks):

    if base_url != APPROVED_BASE_URL:

        raise VerificationConfigurationError(
            "Unapproved verification target"
        )

    with make_client() as client:

        return [
            execute_check(
                client,
                base_url,
                check
            )
            for check in checks
        ]


def execute_verification(
    base_url,
    category_code,
    contract_definition,
    ticket_parameters
):

    checks = prepare_checks(
        category_code,
        contract_definition,
        ticket_parameters
    )

    results = execute_checks(
        base_url,
        checks
    )

    decision = decide_outcome(
        checks,
        results
    )

    return {
        "checks": checks,
        "results": results,
        **decision
    }
