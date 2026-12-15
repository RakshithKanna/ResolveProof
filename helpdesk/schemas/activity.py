from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class NotificationRead(BaseModel):

    notification_id: int
    recipient_id: int
    ticket_id: int
    message: str
    is_read: bool
    created_at: datetime


class AuditRead(BaseModel):

    audit_id: int
    ticket_id: int | None
    actor_id: int | None
    actor_type: Literal["USER", "SYSTEM"]

    event_type: str
    event_source: str
    event_description: str
    event_details: dict | None

    created_at: datetime