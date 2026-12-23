from typing import Literal

from helpdesk.core.resource_catalog import APPROVED_BASE_URL

from pydantic import BaseModel, ConfigDict, Field


class AssetCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    asset_name: str = Field(
        min_length=1,
        max_length=80
    )

    base_url: Literal[APPROVED_BASE_URL]

    description: str | None = Field(
        default=None,
        max_length=200
    )


class AssetRead(BaseModel):

    asset_id: int
    asset_name: str
    base_url: str
    description: str | None
    is_active: bool