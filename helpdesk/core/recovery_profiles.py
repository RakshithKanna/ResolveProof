"""Trusted, versioned Company Lab policy. Diagnostic observations never set expectations."""

from helpdesk.core.resource_catalog import APPROVED_BASE_URL, supports_operation

PROFILES = {
    "ACCESS": dict(name="Employee resource access", category_code="ACCESS_PERMISSION",
                   contract_code="ACCESS_RECOVERY", required_evidence="employee_access_snapshot"),
    "APPLICATION": dict(name="Application resource recovery", category_code="APPLICATION_FAILURE",
                        contract_code="APPLICATION_RECOVERY", required_evidence="application_health"),
    "DATABASE": dict(name="Database-backed resource recovery", category_code="DATABASE_CONNECTIVITY",
                     contract_code="DATABASE_RECOVERY", required_evidence="database_diagnostics"),
}

# Independent approved demo entitlements and known-good resource fixtures.
POLICY_VERSION = 1
ACCOUNTS = {
    "priya": ("HR", ["notices.read", "employees.read", "salary.read"]),
    "arun": ("Employee", ["notices.read"]),
}
RESOURCES = {
    "company_notices": ("notices.read", "Welcome to the company portal."),
    "employee_records": ("employees.read", "Sample employee records."),
    "salary_records": ("salary.read", "Sample salary information."),
    "system_settings": ("settings.read", "Sample internal system configuration."),
}


def get_profile(key):
    if not isinstance(key, str) or key not in PROFILES:
        raise ValueError("Unsupported recovery profile")
    return PROFILES[key].copy()


def expected_parameters(ticket, mapping, definition):
    key = ticket["affected_resource_key"]
    operation = ticket["affected_operation"]
    if (ticket["scope_revision"] < 1 or ticket["incident_scope"] !=
            {"kind": "RESOURCE", "resource_key": key, "operation": operation}
            or key not in RESOURCES or not supports_operation(APPROVED_BASE_URL, key, operation)):
        raise ValueError("Automatic verification requires an explicit supported resource and operation")
    alias = mapping["target_username"]
    if alias not in ACCOUNTS or mapping["target_origin"] != APPROVED_BASE_URL:
        raise ValueError("No trusted recovery policy for this account")
    role, permissions = ACCOUNTS[alias]
    permission, content = RESOURCES[key]
    if permission not in permissions:
        raise ValueError("Approved policy does not grant the reporter this operation")
    values = dict(company_user_id=mapping["target_user_id"], authorized_account_alias=alias,
                  expected_role=role, expected_permissions=permissions.copy(), resource_key=key,
                  expected_content=content, prohibited_resource_key="system_settings")
    for other, (_, grants) in ACCOUNTS.items():
        if permission not in grants:
            values["unauthorized_account_alias"] = other
            break
    required = definition.get("ticket_parameters")
    if not isinstance(required, dict) or not set(required).issubset(values):
        raise ValueError("No safe control account or parameter for this contract and resource")
    return {name: values[name] for name in required}


def binding(ticket, mapping, contract):
    return dict(ticket_id=ticket["ticket_id"], contract_version_id=contract["contract_version_id"],
                mapping_id=mapping["mapping_id"], target_user_id=mapping["target_user_id"],
                reported_by=ticket["reported_by"], asset_id=ticket["asset_id"],
                scope_revision=ticket["scope_revision"], resource_key=ticket["affected_resource_key"],
                operation=ticket["affected_operation"], policy_version=POLICY_VERSION)


def bind_parameters(profile_key, definition, evidence, ticket, mapping):
    profile = get_profile(profile_key)
    if evidence["test_function"] != profile["required_evidence"]:
        raise ValueError("Diagnostic evidence does not match recovery profile")
    snapshot = evidence["parameters_snapshot"]
    if snapshot.get("scope_revision") != ticket["scope_revision"]:
        raise ValueError("Diagnostic scope changed. Collect new evidence")
    if profile_key == "ACCESS":
        observed = evidence["observed_result"].get("data") or {}
        if (evidence["status"] != "COLLECTED"
                or observed.get("username") != mapping["target_username"]
                or observed.get("user_id") != mapping["target_user_id"]
                or snapshot.get("company_user_id") != mapping["target_user_id"]
                or snapshot.get("mapping_id") != mapping["mapping_id"]):
            raise ValueError("Collect fresh access evidence for the mapped reporter")
    return expected_parameters(ticket, mapping, definition)
