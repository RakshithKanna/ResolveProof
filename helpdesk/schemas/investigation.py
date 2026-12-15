from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)


class InvestigationConfirm(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    root_cause: str = Field(
        min_length=10,
        max_length=1000
    )

    contract_version_id: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    diagnostic_id: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    profile_key: Literal[
        "PRIYA_SALARY_ACCESS",
        "EMPLOYEE_RECORDS_RECOVERY",
        "COMPANY_DATABASE_RECOVERY"
    ]


class InvestigationRead(BaseModel):

    ticket_id: int
    status: str
    assigned_engineer_id: int | None

    suggested_category_id: int | None
    confirmed_category_id: int | None

    provisional_contract_version_id: int | None
    confirmed_contract_version_id: int | None

    root_cause: str | None
    ticket_parameters: dict