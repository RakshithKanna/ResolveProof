from copy import deepcopy


def check(name, test_type, parameters, expected):
    return {
        "test_name": name,
        "test_type": test_type,
        "parameters": parameters,
        "expected_result": expected,
        "is_mandatory": True
    }


CHECKS = {
    "access_policy": check(
        "Verify employee access policy",
        "SECURITY",
        {
            "user_id": "$company_user_id"
        },
        {
            "is_active": True,
            "role": "$expected_role",
            "effective_permissions": "$expected_permissions"
        }
    ),

    "resource_access_allowed": check(
        "Verify required resource access",
        "FUNCTIONAL",
        {
            "account_alias": "$authorized_account_alias",
            "user_id": "$company_user_id",
            "resource_key": "$resource_key"
        },
        {
            "status_code": 200
        }
    ),

    "forbidden_resource_denied": check(
        "Verify prohibited resource access",
        "SECURITY",
        {
            "account_alias": "$authorized_account_alias",
            "user_id": "$company_user_id",
            "resource_key": "$prohibited_resource_key"
        },
        {
            "status_code": 403
        }
    ),

    "anonymous_resource_denied": check(
        "Reject unauthenticated resource access",
        "SECURITY",
        {
            "resource_key": "$resource_key"
        },
        {
            "status_code": 401
        }
    ),

    "application_health": check(
        "Verify application availability",
        "FUNCTIONAL",
        {},
        {
            "status_code": 200,
            "service": "company_lab"
        }
    ),

    "resource_content_matches": check(
        "Verify resource functionality and content",
        "FUNCTIONAL",
        {
            "account_alias": "$authorized_account_alias",
            "resource_key": "$resource_key"
        },
        {
            "status_code": 200,
            "content": "$expected_content"
        }
    ),

    "other_account_denied": check(
        "Verify unauthorized employee is denied",
        "SECURITY",
        {
            "account_alias": "$unauthorized_account_alias",
            "resource_key": "$resource_key"
        },
        {
            "status_code": 403
        }
    ),

    "database_query": check(
        "Verify database connectivity and query execution",
        "FUNCTIONAL",
        {},
        {
            "connected": True,
            "query_successful": True,
            "database_name": "company_lab_db"
        }
    ),

    "database_security": check(
        "Verify database account and schema privileges",
        "SECURITY",
        {},
        {
            "account_username": "company_lab_app",
            "schema_privileges": [
                "DELETE",
                "INSERT",
                "SELECT",
                "UPDATE"
            ]
        }
    )
}


PARAMETERS = {
    "company_user_id": {
        "type": "integer",
        "description": "Affected employee's Company Lab user ID"
    },
    "expected_role": {
        "type": "string",
        "description": "Approved intended Company Lab role"
    },
    "expected_permissions": {
        "type": "list[string]",
        "description": "Complete approved permission set"
    },
    "authorized_account_alias": {
        "type": "string",
        "description": "Reference to an authorized test account"
    },
    "unauthorized_account_alias": {
        "type": "string",
        "description": "Reference to a prohibited test account"
    },
    "resource_key": {
        "type": "string",
        "description": "Affected Company Lab resource"
    },
    "prohibited_resource_key": {
        "type": "string",
        "description": "Resource that must remain inaccessible"
    },
    "expected_content": {
        "type": "string",
        "description": "Approved expected resource content"
    }
}


REQUIRED_CHECKS = {
    "ACCESS_PERMISSION": [
        "access_policy",
        "resource_access_allowed",
        "forbidden_resource_denied"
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


def build_definition(category_code, selected_checks):

    if category_code not in REQUIRED_CHECKS:
        raise ValueError("Unsupported incident category")

    if len(selected_checks) != len(set(selected_checks)):
        raise ValueError("Duplicate verification checks")

    unknown = set(selected_checks) - set(CHECKS)

    if unknown:
        raise ValueError("Unsupported verification checks")

    missing = (
        set(REQUIRED_CHECKS[category_code])
        - set(selected_checks)
    )

    if missing:
        raise ValueError(
            "Missing mandatory checks: "
            + ", ".join(sorted(missing))
        )

    tests = []
    required_parameters = set()

    for check_name in selected_checks:

        definition = deepcopy(CHECKS[check_name])

        definition["test_key"] = check_name
        definition["test_function"] = check_name

        tests.append(definition)

        values = (
            list(definition["parameters"].values())
            + list(definition["expected_result"].values())
        )

        for value in values:

            if isinstance(value, str) and value.startswith("$"):
                required_parameters.add(value[1:])

    return {
        "schema_version": 1,

        "ticket_parameters": {
            name: deepcopy(PARAMETERS[name])
            for name in sorted(required_parameters)
        },

        "tests": tests
    }