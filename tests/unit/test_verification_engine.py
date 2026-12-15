import pytest

from helpdesk.core.contract_catalog import (
    build_definition
)

from helpdesk.engines.verification_engine import (
    VerificationConfigurationError,
    prepare_checks,
    evaluate_check,
    decide_outcome
)


ACCESS_CHECKS = [
    "access_policy",
    "resource_access_allowed",
    "forbidden_resource_denied",
    "anonymous_resource_denied"
]


APPLICATION_CHECKS = [
    "application_health",
    "resource_content_matches",
    "other_account_denied",
    "anonymous_resource_denied"
]


DATABASE_CHECKS = [
    "database_query",
    "database_security",
    "resource_content_matches",
    "other_account_denied",
    "anonymous_resource_denied"
]


PARAMETERS = {
    "company_user_id": 42,
    "expected_role": "HR",

    "expected_permissions": [
        "notices.read",
        "employees.read",
        "salary.read"
    ],

    "authorized_account_alias": "priya",
    "unauthorized_account_alias": "arun",
    "resource_key": "salary_records",
    "prohibited_resource_key": "system_settings",
    "expected_content": "Sample employee records."
}


def make_contract(category, selected_checks):

    definition = build_definition(
        category,
        selected_checks
    )

    parameters = {
        name: PARAMETERS[name]
        for name in definition["ticket_parameters"]
    }

    if category != "ACCESS_PERMISSION":

        parameters["resource_key"] = "employee_records"

    parameters["_investigation"] = {
        "profile_key": "TEST_PROFILE",
        "diagnostic_id": 1,
        "confirmed_by": 3
    }

    return definition, parameters


def prepared_checks(
    category="ACCESS_PERMISSION",
    selected_checks=ACCESS_CHECKS
):

    definition, parameters = make_contract(
        category,
        selected_checks
    )

    return prepare_checks(
        category,
        definition,
        parameters
    )


def find_check(checks, name):

    return next(
        check
        for check in checks
        if check["test_function"] == name
    )


@pytest.mark.parametrize(
    "category,selected_checks,count",
    [
        ("ACCESS_PERMISSION", ACCESS_CHECKS, 4),
        ("APPLICATION_FAILURE", APPLICATION_CHECKS, 4),
        ("DATABASE_CONNECTIVITY", DATABASE_CHECKS, 5)
    ]
)
def test_contract_preparation(
    category,
    selected_checks,
    count
):

    checks = prepared_checks(
        category,
        selected_checks
    )

    assert len(checks) == count

    assert all(
        check["is_mandatory"]
        for check in checks
    )

    for check in checks:

        assert "$" not in str(check["parameters"])

        assert "$" not in str(check["expected_result"])


def test_parameter_binding():

    checks = prepared_checks()

    policy = find_check(
        checks,
        "access_policy"
    )

    assert policy["parameters"]["user_id"] == 42

    assert policy["expected_result"]["role"] == "HR"

    assert set(
        policy["expected_result"]["effective_permissions"]
    ) == {
        "notices.read",
        "employees.read",
        "salary.read"
    }

    allowed = find_check(
        checks,
        "resource_access_allowed"
    )

    assert allowed["parameters"]["resource_key"] == (
        "salary_records"
    )

    denied = find_check(
        checks,
        "forbidden_resource_denied"
    )

    assert denied["parameters"]["resource_key"] == (
        "system_settings"
    )


@pytest.mark.parametrize(
    "mode",
    [
        "missing_parameter",
        "invalid_user_id",
        "duplicate_permissions",
        "extra_parameter",
        "unsupported_function",
        "missing_required_check",
        "modified_expected_result",
        "optional_check"
    ]
)
def test_invalid_contract_configuration(mode):

    definition, parameters = make_contract(
        "ACCESS_PERMISSION",
        ACCESS_CHECKS
    )

    if mode == "missing_parameter":

        parameters.pop("expected_role")

    elif mode == "invalid_user_id":

        parameters["company_user_id"] = True

    elif mode == "duplicate_permissions":

        parameters["expected_permissions"] = [
            "salary.read",
            "salary.read"
        ]

    elif mode == "extra_parameter":

        parameters["unexpected_value"] = "Admin"

    elif mode == "unsupported_function":

        definition["tests"][0]["test_function"] = (
            "unsupported_check"
        )

    elif mode == "missing_required_check":

        definition["tests"].pop(0)

    elif mode == "modified_expected_result":

        definition["tests"][0]["expected_result"][
            "role"
        ] = "Admin"

    elif mode == "optional_check":

        definition["tests"][0]["is_mandatory"] = False

    with pytest.raises(
        VerificationConfigurationError
    ):

        prepare_checks(
            "ACCESS_PERMISSION",
            definition,
            parameters
        )


@pytest.mark.parametrize(
    "changes,expected_status",
    [
        (
            {},
            "PASSED"
        ),

        (
            {"role": "Admin"},
            "FAILED"
        ),

        (
            {
                "effective_permissions": [
                    "notices.read"
                ]
            },
            "FAILED"
        ),

        (
            {
                "effective_permissions": [
                    "notices.read",
                    "employees.read",
                    "salary.read",
                    "settings.read"
                ]
            },
            "FAILED"
        ),

        (
            {"is_active": False},
            "FAILED"
        ),

        (
            {"_remove": "role"},
            "INCONCLUSIVE"
        ),

        (
            {"is_active": 1},
            "INCONCLUSIVE"
        ),

        (
            {
                "effective_permissions": [
                    "notices.read",
                    "notices.read"
                ]
            },
            "INCONCLUSIVE"
        )
    ]
)
def test_access_policy_evaluation(
    changes,
    expected_status
):

    check = find_check(
        prepared_checks(),
        "access_policy"
    )

    actual = {
        "is_active": True,
        "role": "HR",
        "effective_permissions": [
            "salary.read",
            "employees.read",
            "notices.read"
        ]
    }

    actual.update(changes)

    if "_remove" in actual:

        actual.pop(actual.pop("_remove"))

    result = evaluate_check(check, actual)

    assert result["status"] == expected_status


@pytest.mark.parametrize(
    "actual,error",
    [
        (None, None),

        (
            {
                "is_active": True,
                "role": "HR",
                "effective_permissions": [
                    "notices.read",
                    "employees.read",
                    "salary.read"
                ]
            },
            "Connection timeout"
        )
    ]
)
def test_unavailable_evidence(actual, error):

    check = find_check(
        prepared_checks(),
        "access_policy"
    )

    result = evaluate_check(
        check,
        actual_result=actual,
        error_message=error
    )

    assert result["status"] == "INCONCLUSIVE"


@pytest.mark.parametrize(
    "status_code,expected_status",
    [
        (200, "PASSED"),
        (403, "FAILED")
    ]
)
def test_functional_access_check(
    status_code,
    expected_status
):

    check = find_check(
        prepared_checks(),
        "resource_access_allowed"
    )

    result = evaluate_check(
        check,
        {"status_code": status_code}
    )

    assert result["status"] == expected_status


@pytest.mark.parametrize(
    "content,expected_status",
    [
        ("Sample employee records.", "PASSED"),
        ("   ", "FAILED")
    ]
)
def test_application_content(
    content,
    expected_status
):

    checks = prepared_checks(
        "APPLICATION_FAILURE",
        APPLICATION_CHECKS
    )

    check = find_check(
        checks,
        "resource_content_matches"
    )

    result = evaluate_check(
        check,
        {
            "status_code": 200,
            "content": content
        }
    )

    assert result["status"] == expected_status


@pytest.mark.parametrize(
    "extra_privilege,expected_status",
    [
        (False, "PASSED"),
        (True, "FAILED")
    ]
)
def test_database_privileges(
    extra_privilege,
    expected_status
):

    checks = prepared_checks(
        "DATABASE_CONNECTIVITY",
        DATABASE_CHECKS
    )

    check = find_check(
        checks,
        "database_security"
    )

    privileges = [
        "SELECT",
        "INSERT",
        "UPDATE",
        "DELETE"
    ]

    if extra_privilege:

        privileges.append("CREATE")

    result = evaluate_check(
        check,
        {
            "account_username": "company_lab_app",
            "schema_privileges": privileges
        }
    )

    assert result["status"] == expected_status


@pytest.mark.parametrize(
    "first,second,outcome,ticket_status",
    [
        (
            "PASSED",
            "PASSED",
            "PASSED",
            "VERIFIED_RESOLVED"
        ),

        (
            "FAILED",
            "PASSED",
            "FAILED",
            "VERIFICATION_FAILED"
        ),

        (
            "PASSED",
            "INCONCLUSIVE",
            "INCONCLUSIVE",
            "EVIDENCE_REQUIRED"
        ),

        (
            "FAILED",
            "INCONCLUSIVE",
            "FAILED",
            "VERIFICATION_FAILED"
        )
    ]
)
def test_overall_verification_decision(
    first,
    second,
    outcome,
    ticket_status
):

    checks = prepared_checks()

    results = [
        evaluate_check(
            check,
            check["expected_result"]
        )
        for check in checks
    ]

    results[0]["status"] = first
    results[1]["status"] = second

    decision = decide_outcome(
        checks,
        results
    )

    assert decision["outcome"] == outcome

    assert decision["ticket_status"] == ticket_status


@pytest.mark.parametrize(
    "mode",
    [
        "missing",
        "duplicate",
        "unexpected",
        "invalid_status"
    ]
)
def test_incomplete_verification_results(mode):

    checks = prepared_checks()

    results = [
        evaluate_check(
            check,
            check["expected_result"]
        )
        for check in checks
    ]

    if mode == "missing":

        results.pop()

    elif mode == "duplicate":

        results.append(results[0].copy())

    elif mode == "unexpected":

        results[0]["test_key"] = "unknown_check"

    elif mode == "invalid_status":

        results[0]["status"] = "UNKNOWN"

    decision = decide_outcome(
        checks,
        results
    )

    assert decision["outcome"] == "INCONCLUSIVE"

    assert decision["ticket_status"] == (
        "EVIDENCE_REQUIRED"
    )