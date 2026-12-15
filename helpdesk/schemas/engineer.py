from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


CategoryID = Annotated[
    int,
    Field(strict=True, gt=0, le=2147483647)
]


class CategoryRead(BaseModel):

    category_id: int
    category_code: str
    category_name: str


class SpecializationUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    category_ids: list[CategoryID] = Field(
        max_length=50
    )

    @field_validator("category_ids")
    @classmethod
    def validate_unique_categories(cls, values):

        if len(values) != len(set(values)):
            raise ValueError("Duplicate category IDs")

        return values


class EngineerRead(BaseModel):

    user_id: int
    full_name: str
    username: str
    specializations: list[CategoryRead]