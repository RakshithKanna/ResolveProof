from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CorrectiveActionCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    action_description: str = Field(
        min_length=10,
        max_length=2000
    )


class CorrectiveActionRead(BaseModel):

    action_id: int
    ticket_id: int
    engineer_id: int
    action_description: str
    created_at: datetime


class CorrectiveActionSubmission(BaseModel):

    action: CorrectiveActionRead
    ticket_status: Literal["PENDING_VERIFICATION"]