from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)

from helpdesk.core.contract_catalog import CHECKS


class ContractCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    contract_code: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^[A-Z][A-Z0-9_]*$"
    )

    version_number: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    contract_name: str = Field(
        min_length=1,
        max_length=100
    )

    category_id: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    asset_id: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    checks: list[str] = Field(
        min_length=1,
        max_length=9
    )

    @field_validator("checks")
    @classmethod
    def validate_checks(cls, values):

        if len(values) != len(set(values)):
            raise ValueError("Duplicate verification checks")

        if not set(values).issubset(CHECKS):
            raise ValueError("Unsupported verification checks")

        return values


class ContractRead(BaseModel):

    contract_version_id: int
    contract_code: str
    version_number: int
    contract_name: str
    category_id: int
    asset_id: int
    contract_definition: dict
    approved_by: int
    approved_at: datetime