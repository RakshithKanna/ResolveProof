import json

from copy import deepcopy

from helpdesk.core.contract_catalog import (
    build_definition
)


class VerificationConfigurationError(ValueError):
    pass


PARAMETER_TYPES = {
    "company_user_id": int,
    "expected_role": str,
    "expected_permissions": list,
    "authorized_account_alias": str,
    "unauthorized_account_alias": str,
    "resource_key": str,
    "prohibited_resource_key": str,
    "expected_content": str
}


UNORDERED_FIELDS = {
    "effective_permissions",
    "schema_privileges"
}


OUTCOME_STATES = {
    "PASSED": "VERIFIED_RESOLVED",
    "FAILED": "VERIFICATION_FAILED",
    "INCONCLUSIVE": "EVIDENCE_REQUIRED"
}


def validate_parameter(name, value):

    expected_type = PARAMETER_TYPES.get(name)

    if expected_type is None:

        raise VerificationConfigurationError(
            f"Unsupported parameter: {name}"
        )

    if type(value) is not expected_type:

        raise VerificationConfigurationError(
            f"Invalid parameter type: {name}"
        )

    if expected_type is int:

        if not 0 < value <= 2147483647:

            raise VerificationConfigurationError(
                f"Invalid integer parameter: {name}"
            )

    elif expected_type is str:

        if not value.strip():

            raise VerificationConfigurationError(
                f"Empty parameter: {name}"
            )

    elif expected_type is list:

        if not all(
            type(item) is str and item.strip()
            for item in value
        ):

            raise VerificationConfigurationError(
                f"Invalid list parameter: {name}"
            )

        if len(value) != len(set(value)):

            raise VerificationConfigurationError(
                f"Duplicate list values: {name}"
            )


def resolve_placeholders(value, parameters):

    if isinstance(value, str) and value.startswith("$"):

        name = value[1:]

        if name not in parameters:

            raise VerificationConfigurationError(
                f"Missing parameter: {name}"
            )

        return deepcopy(parameters[name])

    if isinstance(value, dict):

        return {
            key: resolve_placeholders(item, parameters)
            for key, item in value.items()
        }

    if isinstance(value, list):

        return [
            resolve_placeholders(item, parameters)
            for item in value
        ]

    return deepcopy(value)


def prepare_checks(
    category_code,
    contract_definition,
    ticket_parameters
):

    if not isinstance(contract_definition, dict):

        raise VerificationConfigurationError(
            "Invalid contract definition"
        )

    if not isinstance(ticket_parameters, dict):

        raise VerificationConfigurationError(
            "Invalid ticket parameters"
        )

    if (
        type(contract_definition.get("schema_version")) is not int
        or contract_definition["schema_version"] != 1
    ):

        raise VerificationConfigurationError(
            "Unsupported contract schema version"
        )

    # Validate against the supported version 1 catalogue
    try:

        selected_checks = [
            check["test_function"]
            for check in contract_definition["tests"]
        ]

        canonical_definition = build_definition(
            category_code,
            selected_checks
        )

        if json.dumps(
            canonical_definition,
            sort_keys=True
        ) != json.dumps(
            contract_definition,
            sort_keys=True
        ):

            raise VerificationConfigurationError(
                "Contract differs from supported definition"
            )

    except (ValueError, KeyError, TypeError) as error:

        raise VerificationConfigurationError(
            "Invalid or unsupported contract definition"
        ) from error

    required = set(
        canonical_definition["ticket_parameters"]
    )

    provided = (
        set(ticket_parameters) - {"_investigation"}
    )

    if required != provided:

        raise VerificationConfigurationError(
            "Ticket parameters do not match contract requirements"
        )

    for name in required:

        validate_parameter(
            name,
            ticket_parameters[name]
        )

    if (
        "resource_key" in required
        and "prohibited_resource_key" in required
        and ticket_parameters["resource_key"]
        == ticket_parameters["prohibited_resource_key"]
    ):

        raise VerificationConfigurationError(
            "Allowed and prohibited resources must differ"
        )

    if (
        "authorized_account_alias" in required
        and "unauthorized_account_alias" in required
        and ticket_parameters["authorized_account_alias"]
        == ticket_parameters["unauthorized_account_alias"]
    ):

        raise VerificationConfigurationError(
            "Authorized and unauthorized accounts must differ"
        )

    checks = []

    for test in canonical_definition["tests"]:

        prepared = deepcopy(test)

        prepared["parameters"] = resolve_placeholders(
            test["parameters"],
            ticket_parameters
        )

        prepared["expected_result"] = resolve_placeholders(
            test["expected_result"],
            ticket_parameters
        )

        checks.append(prepared)

    if not checks:

        raise VerificationConfigurationError(
            "Contract contains no verification checks"
        )

    return checks


def compatible_evidence(field, expected, actual):

    if type(expected) is not type(actual):
        return False

    if field in UNORDERED_FIELDS:

        if not isinstance(actual, list):
            return False

        if not all(
            type(item) is str for item in actual
        ):
            return False

        if len(actual) != len(set(actual)):
            return False

    return True


def compare_value(field, expected, actual):

    if field in UNORDERED_FIELDS:

        return set(expected) == set(actual)

    return expected == actual


def evaluate_check(
    check,
    actual_result=None,
    error_message=None
):

    expected = check["expected_result"]

    result = {
        "test_key": check["test_key"],
        "test_name": check["test_name"],
        "test_function": check["test_function"],
        "test_type": check["test_type"],
        "expected_result": deepcopy(expected),
        "actual_result": {},
        "is_mandatory": check["is_mandatory"],
        "status": "INCONCLUSIVE",
        "error_message": None
    }

    # Keep only evidence fields required by this check
    if isinstance(actual_result, dict):

        result["actual_result"] = {
            field: deepcopy(actual_result[field])
            for field in expected
            if field in actual_result
            and compatible_evidence(
                field,
                expected[field],
                actual_result[field]
            )
        }

    # Communication or execution failure
    if error_message is not None:

        result["error_message"] = (
            error_message or "Check execution failed"
        )

        return result

    if not isinstance(actual_result, dict):

        result["error_message"] = (
            "Verification evidence unavailable"
        )

        return result

    missing = [
        field
        for field in expected
        if field not in result["actual_result"]
    ]

    if missing:

        result["error_message"] = (
            "Missing or invalid evidence fields: "
            + ", ".join(missing)
        )

        return result

    mismatches = [
        field
        for field in expected
        if not compare_value(
            field,
            expected[field],
            result["actual_result"][field]
        )
    ]

    if mismatches:

        result["status"] = "FAILED"

        result["error_message"] = (
            "Expected result mismatch: "
            + ", ".join(mismatches)
        )

    else:

        result["status"] = "PASSED"

    return result


def decide_outcome(checks, results):

    def decision(outcome, reason):

        return {
            "outcome": outcome,
            "decision_reason": reason,
            "ticket_status": OUTCOME_STATES[outcome]
        }

    expected_keys = {
        check["test_key"]
        for check in checks
    }

    result_keys = [
        result.get("test_key")
        for result in results
    ]

    # Missing, unexpected or duplicate results
    if (
        not checks
        or len(expected_keys) != len(checks)
        or len(result_keys) != len(set(result_keys))
        or set(result_keys) != expected_keys
    ):

        return decision(
            "INCONCLUSIVE",
            "Verification results are incomplete or inconsistent"
        )

    if any(
        result.get("status") not in OUTCOME_STATES
        for result in results
    ):

        return decision(
            "INCONCLUSIVE",
            "Invalid verification result status"
        )

    mandatory_keys = {
        check["test_key"]
        for check in checks
        if check["is_mandatory"]
    }

    if not mandatory_keys:

        return decision(
            "INCONCLUSIVE",
            "No mandatory verification checks"
        )

    mandatory_results = [
        result
        for result in results
        if result["test_key"] in mandatory_keys
    ]

    failed = [
        result["test_key"]
        for result in mandatory_results
        if result["status"] == "FAILED"
    ]

    inconclusive = [
        result["test_key"]
        for result in mandatory_results
        if result["status"] == "INCONCLUSIVE"
    ]

    if failed:

        return decision(
            "FAILED",
            "Mandatory checks failed: "
            + ", ".join(failed)
        )

    if inconclusive:

        return decision(
            "INCONCLUSIVE",
            "Insufficient evidence for mandatory checks: "
            + ", ".join(inconclusive)
        )

    return decision(
        "PASSED",
        "All mandatory verification checks passed"
    )