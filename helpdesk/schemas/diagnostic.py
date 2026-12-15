from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)


class DiagnosticRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    company_user_id: int | None = Field(
        default=None,
        strict=True,
        gt=0,
        le=2147483647
    )


class DiagnosticRead(BaseModel):

    diagnostic_id: int
    ticket_id: int
    contract_version_id: int | None
    test_name: str
    test_function: str
    parameters_snapshot: dict
    observed_result: dict
    status: Literal["COLLECTED", "ERROR"]
    error_message: str | None
    collected_at: datetime


# Validate evidence received from Company Lab

class EvidenceModel(BaseModel):

    model_config = ConfigDict(
        strict=True,
        extra="ignore"
    )


class ApplicationHealth(EvidenceModel):

    service: Literal["company_lab"]
    status: str


class DiagnosticHealth(EvidenceModel):

    service: Literal["company_lab_diagnostics"]
    status: str


class DatabaseEvidence(EvidenceModel):

    connected: bool
    query_successful: bool
    database_account: str
    database_name: str
    employee_count: int
    schema_privileges: list[str]


class ResourceAccess(EvidenceModel):

    resource_key: str
    required_permission: str
    access_allowed: bool


class EmployeeAccessEvidence(EvidenceModel):

    user_id: int
    username: str
    role: str
    is_active: bool
    effective_permissions: list[str]
    resource_access: list[ResourceAccess]