"""Supported resource operations, independent of employee entitlements."""

from dataclasses import dataclass


from pathlib import Path

from dotenv import dotenv_values


_port = dotenv_values(Path(__file__).resolve().parents[2] / ".env").get("COMPANY_PORT", "8001")
if _port not in {"8001", "8111"}:
    raise RuntimeError("Unsupported Company Lab port")
APPROVED_BASE_URL = f"http://127.0.0.1:{_port}"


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
