from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)

from helpdesk.schemas.incident_scope import IncidentScopeRead, ReportedScope


class TicketCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    title: str = Field(
        min_length=1,
        max_length=100
    )

    description: str = Field(
        min_length=1,
        max_length=2000
    )

    asset_id: int = Field(
        strict=True,
        gt=0,
        le=2147483647
    )

    # V1.0 clients omit this field. Only an explicit choice records scope.
    incident_scope: ReportedScope | None = None


class TicketRead(BaseModel):

    ticket_id: int
    title: str
    description: str
    reported_by: int
    asset_id: int
    incident_scope: IncidentScopeRead | None

    assigned_engineer_id: int | None

    suggested_category_id: int | None
    confirmed_category_id: int | None

    provisional_contract_version_id: int | None
    confirmed_contract_version_id: int | None

    status: str

    created_at: datetime
    updated_at: datetime
