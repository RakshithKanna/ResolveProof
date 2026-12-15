from copy import deepcopy


PROFILES = {

    "PRIYA_SALARY_ACCESS": {
        "name": "Priya Salary Access Recovery",
        "category_code": "ACCESS_PERMISSION",
        "contract_code": "ACCESS_RECOVERY",
        "required_evidence": "employee_access_snapshot",
        "expected_username": "priya",

        "parameters": {
            "expected_role": "HR",

            "expected_permissions": [
                "notices.read",
                "employees.read",
                "salary.read"
            ],

            "authorized_account_alias": "priya",
            "resource_key": "salary_records",
            "prohibited_resource_key": "system_settings"
        }
    },

    "EMPLOYEE_RECORDS_RECOVERY": {
        "name": "Employee Records Functionality Recovery",
        "category_code": "APPLICATION_FAILURE",
        "contract_code": "APPLICATION_RECOVERY",
        "required_evidence": "application_health",

        "parameters": {
            "authorized_account_alias": "priya",
            "unauthorized_account_alias": "arun",
            "resource_key": "employee_records",
            "expected_content": "Sample employee records."
        }
    },

    "COMPANY_DATABASE_RECOVERY": {
        "name": "Company Database Recovery",
        "category_code": "DATABASE_CONNECTIVITY",
        "contract_code": "DATABASE_RECOVERY",
        "required_evidence": "database_diagnostics",

        "parameters": {
            "authorized_account_alias": "priya",
            "unauthorized_account_alias": "arun",
            "resource_key": "employee_records",
            "expected_content": "Sample employee records."
        }
    }
}


def get_profile(profile_key):

    if profile_key not in PROFILES:
        raise ValueError("Unsupported recovery profile")

    return deepcopy(PROFILES[profile_key])


def bind_parameters(
    profile_key,
    contract_definition,
    evidence
):

    profile = get_profile(profile_key)

    parameters = profile["parameters"]

    if evidence["test_function"] != profile["required_evidence"]:
        raise ValueError(
            "Diagnostic evidence does not match recovery profile"
        )

    if profile["category_code"] == "ACCESS_PERMISSION":

        if evidence["status"] != "COLLECTED":
            raise ValueError(
                "Valid employee access evidence is required"
            )

        observed = evidence["observed_result"].get(
            "data", {}
        )

        if observed.get("username") != profile["expected_username"]:
            raise ValueError(
                "Affected employee does not match recovery profile"
            )

        company_user_id = observed.get("user_id")

        if (
            type(company_user_id) is not int
            or company_user_id <= 0
            or company_user_id > 2147483647
        ):
            raise ValueError(
                "Invalid affected employee identity"
            )

        if evidence["parameters_snapshot"].get(
            "company_user_id"
        ) != company_user_id:
            raise ValueError(
                "Diagnostic employee identity mismatch"
            )

        parameters["company_user_id"] = company_user_id

    if contract_definition.get("schema_version") != 1:
        raise ValueError(
            "Unsupported contract schema version"
        )

    required = contract_definition["ticket_parameters"]

    if not set(required).issubset(parameters):
        raise ValueError(
            "Recovery profile cannot supply all contract parameters"
        )

    return {
        name: parameters[name]
        for name in required
    }