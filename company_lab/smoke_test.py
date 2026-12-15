from getpass import getpass

import httpx

from company_lab.services.diagnostic_service import (
    get_diagnostic_key
)


COMPANY_URL = "http://127.0.0.1:8001"
HELPDESK_URL = "http://127.0.0.1:8000"


EXPECTED_USERS = {
    "arun": {
        "role": "Employee",
        "permissions": {"notices.read"}
    },
    "priya": {
        "role": "HR",
        "permissions": {
            "notices.read",
            "employees.read",
            "salary.read"
        }
    },
    "karthik": {
        "role": "Admin",
        "permissions": {
            "notices.read",
            "employees.read",
            "salary.read",
            "settings.read"
        }
    }
}


RESOURCES = {
    "company_notices": (
        "notices.read",
        "Welcome to the company portal."
    ),
    "employee_records": (
        "employees.read",
        "Sample employee records."
    ),
    "salary_records": (
        "salary.read",
        "Sample salary information."
    ),
    "system_settings": (
        "settings.read",
        "Sample internal system configuration."
    )
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def request(client, method, path, expected=200, **kwargs):

    response = client.request(
        method,
        path,
        **kwargs
    )

    check(
        response.status_code == expected,
        f"{method} {path}: Expected {expected}, "
        f"received {response.status_code}"
    )

    return response.json()


def main():

    diagnostic_headers = {
        "X-Diagnostic-Key": get_diagnostic_key()
    }

    with httpx.Client(
        base_url=COMPANY_URL,
        timeout=10,
        trust_env=False
    ) as company, httpx.Client(
        base_url=HELPDESK_URL,
        timeout=10,
        trust_env=False
    ) as helpdesk:

        # 1. Verify both servers
        data = request(helpdesk, "GET", "/health")
        check(
            data["service"] == "helpdesk",
            "Unexpected helpdesk service"
        )

        data = request(company, "GET", "/health")
        check(
            data["service"] == "company_lab",
            "Unexpected Company Lab service"
        )

        print("[PASS] Both application servers available")

        # 2. Verify diagnostic authentication
        request(
            company, "GET",
            "/diagnostics/health",
            expected=401
        )

        request(
            company, "GET",
            "/diagnostics/health",
            expected=401,
            headers={"X-Diagnostic-Key": "invalid-key"}
        )

        request(
            company, "GET",
            "/diagnostics/health",
            headers=diagnostic_headers
        )

        print("[PASS] Diagnostic API authentication")

        # 3. Verify database connectivity and security
        data = request(
            company, "GET",
            "/diagnostics/database",
            headers=diagnostic_headers
        )

        check(
            data["connected"] is True,
            "Database connectivity failed"
        )

        check(
            data["query_successful"] is True,
            "Database query failed"
        )

        check(
            data["database_name"] == "company_lab_db",
            "Incorrect database"
        )

        check(
            data["approved_account"] is True,
            "Unapproved database account"
        )

        check(
            data["unexpected_schema_privileges"] == [],
            "Unexpected database privileges"
        )

        check(
            set(data["schema_privileges"]) == {
                "SELECT", "INSERT", "UPDATE", "DELETE"
            },
            "Database privilege baseline mismatch"
        )

        print("[PASS] Database connectivity and privilege baseline")

        # 4. Verify each employee
        for username, expected in EXPECTED_USERS.items():

            password = getpass(
                f"\nEnter demo password for {username}: "
            )

            login = request(
                company, "POST", "/auth/login",
                json={
                    "username": username,
                    "password": password
                }
            )

            del password

            headers = {
                "Authorization":
                    f"Bearer {login['access_token']}"
            }

            profile = request(
                company, "GET", "/auth/me",
                headers=headers
            )

            check(
                profile["username"] == username,
                "Unexpected employee identity"
            )

            check(
                profile["role"] == expected["role"],
                f"Incorrect role for {username}"
            )

            permissions = request(
                company, "GET", "/permissions/me",
                headers=headers
            )

            check(
                set(permissions["permissions"])
                == expected["permissions"],
                f"Incorrect permissions for {username}"
            )

            # Verify all protected resources
            for resource_key, resource in RESOURCES.items():

                permission, content = resource

                allowed = (
                    permission in expected["permissions"]
                )

                result = request(
                    company, "GET",
                    f"/resources/{resource_key}",
                    expected=200 if allowed else 403,
                    headers=headers
                )

                if allowed:
                    check(
                        result["content"] == content,
                        f"Incorrect content: {resource_key}"
                    )

                else:
                    check(
                        result == {
                            "detail": "Insufficient permissions"
                        },
                        "Unexpected access-denied response"
                    )

            # Compare diagnostics with intended permissions
            snapshot = request(
                company, "GET",
                f"/diagnostics/users/{profile['user_id']}/access",
                headers=diagnostic_headers
            )

            check(
                snapshot["is_active"] is True,
                f"Inactive employee: {username}"
            )

            check(
                snapshot["role"] == expected["role"],
                "Diagnostic role mismatch"
            )

            check(
                set(snapshot["effective_permissions"])
                == expected["permissions"],
                "Diagnostic permission mismatch"
            )

            access = {
                item["resource_key"]: item["access_allowed"]
                for item in snapshot["resource_access"]
            }

            for resource_key, resource in RESOURCES.items():

                check(
                    access[resource_key]
                    == (resource[0] in expected["permissions"]),
                    f"Diagnostic access mismatch: {resource_key}"
                )

            # Employee token must not authorize diagnostics
            request(
                company, "GET",
                "/diagnostics/health",
                expected=401,
                headers=headers
            )

            print(
                f"[PASS] {username}: Authentication, "
                "permissions, resources and diagnostics"
            )

        # 5. Verify authentication separation
        request(
            company, "GET",
            "/resources/salary_records",
            expected=401
        )

        request(
            company, "GET",
            "/resources/salary_records",
            expected=401,
            headers=diagnostic_headers
        )

        print("[PASS] Employee and diagnostic authentication isolation")

    print("\nALL LIVE INTEGRATION CHECKS PASSED")


if __name__ == "__main__":

    try:
        main()

    except httpx.HTTPError:
        print("[FAIL] HTTP connection or request failed")
        raise SystemExit(1)

    except RuntimeError as error:
        print("[FAIL]", error)
        raise SystemExit(1)

    except (ValueError, KeyError, TypeError):
        print("[FAIL] Unexpected API response structure")
        raise SystemExit(1)