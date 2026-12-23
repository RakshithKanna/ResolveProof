from pathlib import Path
from string import hexdigits

import httpx

from dotenv import dotenv_values

from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.schemas.diagnostic import (
    ApplicationHealth,
    DiagnosticHealth,
    DatabaseEvidence,
    EmployeeAccessEvidence
)


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class DiagnosticConfigurationError(ValueError):
    pass


def get_diagnostic_key():

    key = dotenv_values(ENV_PATH).get(
        "COMPANY_DIAGNOSTIC_API_KEY"
    )

    if (
        not key
        or len(key) != 64
        or any(char not in hexdigits for char in key)
    ):
        raise DiagnosticConfigurationError(
            "Diagnostic API key configuration is invalid"
        )

    return key


def make_client(transport=None):

    return httpx.Client(
        timeout=5.0,
        follow_redirects=False,
        trust_env=False,
        transport=transport
    )


def collect_check(
    client,
    base_url,
    key,
    test_name,
    test_function,
    path,
    response_model,
    protected=True,
    parameters=None
):

    parameters = parameters or {}

    result = {
        "test_name": test_name,
        "test_function": test_function,
        "parameters_snapshot": {
            "endpoint": path,
            **parameters
        },
        "observed_result": {
            "http_status": None
        },
        "status": "ERROR",
        "error_message": None
    }

    headers = (
        {"X-Diagnostic-Key": key}
        if protected
        else {}
    )

    try:

        response = client.get(
            base_url + path,
            headers=headers
        )

    except httpx.TimeoutException:

        result["error_message"] = (
            "Diagnostic request timed out"
        )

        return result

    except httpx.RequestError:

        result["error_message"] = (
            "Unable to communicate with target application"
        )

        return result

    result["observed_result"]["http_status"] = (
        response.status_code
    )

    if response.status_code != 200:

        result["error_message"] = (
            f"Diagnostic endpoint returned HTTP "
            f"{response.status_code}"
        )

        return result

    try:

        evidence = response_model.model_validate(
            response.json()
        ).model_dump()

        if (
            "company_user_id" in parameters
            and evidence["user_id"]
            != parameters["company_user_id"]
        ):
            raise ValueError("Employee identity mismatch")

    except (ValueError, KeyError, TypeError):

        result["error_message"] = (
            "Invalid diagnostic response or identity mismatch"
        )

        return result

    result["observed_result"]["data"] = evidence

    result["status"] = "COLLECTED"

    return result


def collect_employee_snapshot(client, base_url, key, company_user_id):
    if base_url != APPROVED_BASE_URL:
        raise DiagnosticConfigurationError("Unapproved diagnostic target")
    return collect_check(
        client, base_url, key,
        "Employee access policy snapshot",
        "employee_access_snapshot",
        f"/diagnostics/users/{company_user_id}/access",
        EmployeeAccessEvidence,
        parameters={"company_user_id": company_user_id}
    )


def collect_diagnostics(
    base_url: str,
    company_user_id: int | None = None
):

    # Revalidate the target before any network request
    if base_url != APPROVED_BASE_URL:

        raise DiagnosticConfigurationError(
            "Unapproved diagnostic target"
        )

    key = get_diagnostic_key()

    with make_client() as client:

        results = [

            collect_check(
                client,
                base_url,
                key,
                "Application availability",
                "application_health",
                "/health",
                ApplicationHealth,
                protected=False
            ),

            collect_check(
                client,
                base_url,
                key,
                "Diagnostic service availability",
                "diagnostic_health",
                "/diagnostics/health",
                DiagnosticHealth
            ),

            collect_check(
                client,
                base_url,
                key,
                "Database connectivity and privileges",
                "database_diagnostics",
                "/diagnostics/database",
                DatabaseEvidence
            )
        ]

        if company_user_id is not None:

            results.append(
                collect_employee_snapshot(client, base_url, key, company_user_id)
            )

    return results
