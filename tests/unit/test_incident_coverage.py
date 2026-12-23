import pytest

from helpdesk.core.contract_catalog import build_definition, REQUIRED_CHECKS
from helpdesk.core.recovery_profiles import PROFILES, binding, expected_parameters
from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.engines.coverage import incident_checks, validate_results
from helpdesk.engines.verification_engine import evaluate_check, decide_outcome


def scenario(profile, username, resource):
    ticket = dict(ticket_id=90, affected_resource_key=resource, affected_operation="READ", scope_revision=1,
                  reported_by=3, asset_id=4, suggested_category_id=8, provisional_contract_version_id=9,
                  incident_scope=dict(kind="RESOURCE", resource_key=resource, operation="READ"))
    mapping = dict(mapping_id=17, target_user_id=51, target_origin=APPROVED_BASE_URL,
                   target_username=username)
    contract = dict(PROFILES[profile], asset_id=4, category_id=8, contract_version_id=9)
    category = contract["category_code"]
    definition = build_definition(category, REQUIRED_CHECKS[category])
    parameters = expected_parameters(ticket, mapping, definition)
    parameters["_investigation"] = dict(profile_key=profile, binding=binding(ticket, mapping, contract))
    return incident_checks(ticket, mapping, contract, definition, parameters)


@pytest.mark.parametrize("profile,user,key", [
    ("ACCESS", "arun", "company_notices"), ("ACCESS", "priya", "employee_records"),
    ("APPLICATION", "priya", "salary_records"), ("DATABASE", "priya", "salary_records")
])
def test_exact_read(profile, user, key):
    checks = scenario(profile, user, key)
    read = next(c for c in checks if "resource_key" in c["expected_result"])
    policy = next(c for c in checks if c["test_function"] == "access_policy")
    assert policy["expected_result"]["username"] == user
    assert policy["parameters"]["user_id"] == 51
    assert policy["is_mandatory"]
    assert read["parameters"] == dict(user_id=51, account_alias=user, resource_key=key)
    results = [evaluate_check(c, c["expected_result"]) for c in checks]
    validate_results(checks, results)
    assert decide_outcome(checks, results)["outcome"] == "PASSED"
    results[checks.index(read)]["actual_result"]["resource_key"] = "system_settings"
    validate_results(checks, results)
    assert decide_outcome(checks, results)["outcome"] == "INCONCLUSIVE"


@pytest.mark.parametrize("profile,user,key", [
    ("ACCESS", "arun", "salary_records"), ("ACCESS", "priya", "system_settings"),
    ("APPLICATION", "priya", "company_notices"), ("DATABASE", "unknown", "salary_records")
])
def test_no_approved_access_or_control(profile, user, key):
    with pytest.raises(ValueError):
        scenario(profile, user, key)
