"""Supported resource operations, independent of employee entitlements."""

from dataclasses import dataclass


APPROVED_BASE_URL = "http://127.0.0.1:8001"


@dataclass(frozen=True)
class Resource:
    resource_key: str
    display_name: str
    operations: tuple[str, ...]


# Company Lab exposes a single read-only resource route. Keys are server
# configuration, never URLs or paths supplied by the caller.
_RESOURCES = {
    APPROVED_BASE_URL: (
        Resource("company_notices", "Company notices", ("READ",)),
        Resource("employee_records", "Employee records", ("READ",)),
        Resource("salary_records", "Salary records", ("READ",)),
        Resource("system_settings", "System settings", ("READ",)),
    )
}


def resources_for(base_url: str) -> tuple[Resource, ...]:
    return _RESOURCES.get(base_url, ())


def supports_operation(base_url: str, resource_key: str, operation: str) -> bool:
    return any(
        item.resource_key == resource_key and operation in item.operations
        for item in resources_for(base_url)
    )
