"""Apply the incident constraints on top of the immutable version 1 contract."""
import json

from helpdesk.core.recovery_profiles import RESOURCES, binding, expected_parameters, get_profile
from helpdesk.engines.verification_engine import evaluate_check, prepare_checks


def incident_checks(ticket, mapping, contract, definition, parameters):
    investigation = parameters.get("_investigation")
    if not isinstance(investigation, dict):
        raise ValueError("Investigation binding missing")
    profile = get_profile(investigation.get("profile_key"))
    if (contract["category_code"] != profile["category_code"]
            or contract["contract_code"] != profile["contract_code"]
            or ticket["suggested_category_id"] != contract["category_id"]
            or ticket["asset_id"] != contract["asset_id"]
            or ticket["provisional_contract_version_id"] not in (None, contract["contract_version_id"])):
        raise ValueError("Contract does not cover the reported incident")

    checks = prepare_checks(contract["category_code"], definition, parameters)
    expected = expected_parameters(ticket, mapping, definition)
    expected["_investigation"] = {**investigation, "binding": binding(ticket, mapping)}
    if json.dumps(expected, sort_keys=True) != json.dumps(parameters, sort_keys=True):
        raise ValueError("Scope, identity or approved policy changed")

    # Old contracts describe a generic HTTP read. Require evidence of exactly
    # which object was returned and which account performed the read.
    covered = False
    key = ticket["affected_resource_key"]
    for check in checks:
        if check["test_function"] in ("resource_access_allowed", "resource_content_matches"):
            target = check["parameters"]
            if target["resource_key"] != key or target["account_alias"] != mapping["target_username"]:
                raise ValueError("Read does not cover the mapped reporter and resource")
            target["user_id"] = mapping["target_user_id"]
            check["expected_result"].update(resource_key=key, content=RESOURCES[key][1])
            covered = covered or check["is_mandatory"]
    if not covered:
        raise ValueError("No mandatory read covers this incident")
    return checks


def validate_results(checks, results):
    """Only accept a pass supported by evidence for the exact prepared check."""
    by_key = {check["test_key"]: check for check in checks}
    for result in results:
        if result["status"] != "PASSED":
            continue
        check = by_key.get(result["test_key"])
        if (not check or result["test_function"] != check["test_function"]
                or result["expected_result"] != check["expected_result"]
                or evaluate_check(check, result["actual_result"])["status"] != "PASSED"):
            result.update(status="INCONCLUSIVE", error_message="Incident coverage was not demonstrated")
