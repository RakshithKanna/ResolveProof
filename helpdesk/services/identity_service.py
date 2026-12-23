"""Validate a single target through the approved diagnostic interface."""

from helpdesk.core.resource_catalog import APPROVED_BASE_URL
from helpdesk.engines import diagnostic_engine


class MappingError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def validate_identity(origin, target_user_id, employee_username):
    if origin != APPROVED_BASE_URL:
        raise MappingError(422, "Unsupported identity provider")
    try:
        key = diagnostic_engine.get_diagnostic_key()
        with diagnostic_engine.make_client() as client:
            result = diagnostic_engine.collect_employee_snapshot(
                client, origin, key, target_user_id
            )
    except diagnostic_engine.DiagnosticConfigurationError as error:
        raise MappingError(503, "Identity validation unavailable") from error

    observed = result["observed_result"]
    if observed["http_status"] == 404:
        raise MappingError(422, "Target account not found")
    if result["status"] != "COLLECTED":
        raise MappingError(503, "Target identity could not be verified")
    account = observed["data"]
    if not account["is_active"]:
        raise MappingError(422, "Target account is inactive")
    # Company Lab and Helpdesk share canonical usernames, not numeric IDs.
    if account["username"] != employee_username or not employee_username.strip():
        raise MappingError(422, "Target username does not match this employee")
    return account["username"]
