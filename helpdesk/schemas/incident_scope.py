"""Public scope fields for incident submission and display."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from helpdesk.core.resource_catalog import supports_operation


class ReportedScope(BaseModel):
    """The employee describes the symptom in the existing ticket description."""

    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["RESOURCE", "UNKNOWN", "UNSUPPORTED"]
    resource_key: str | None = Field(
        default=None, min_length=1, max_length=100, pattern=r"^[a-z][a-z0-9_]*$"
    )
    operation: Literal["READ"] | None = None

    @model_validator(mode="after")
    def check_selection(self):
        if self.kind == "RESOURCE":
            if self.resource_key is None or self.operation is None:
                raise ValueError("Select both the affected resource and operation")
        elif self.resource_key is not None or self.operation is not None:
            raise ValueError("Describe unknown or unsupported functionality in the ticket")
        return self

    def validate_for_asset(self, base_url: str) -> None:
        """Use the locked asset's registered URL when saving a report."""
        if self.kind == "RESOURCE" and not supports_operation(
            base_url, self.resource_key, self.operation
        ):
            raise ValueError("This application does not support the selected operation")


class IncidentScopeRead(ReportedScope):
    revision: int = Field(ge=1)
