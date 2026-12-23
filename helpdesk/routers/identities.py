from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from helpdesk.repositories import identity_repository as mappings
from helpdesk.routers.auth import require_roles
from helpdesk.services.identity_service import MappingError


def prevent_caching(response: Response):
    response.headers["Cache-Control"] = "no-store"


admin = require_roles("admin")
router = APIRouter(
    prefix="/identity-mappings", tags=["Employee identity mappings"],
    dependencies=[Depends(admin), Depends(prevent_caching)]
)
Identifier = Annotated[int, Field(strict=True, gt=0, le=2147483647)]


class MappingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    employee_id: Identifier
    asset_id: Identifier
    target_user_id: Identifier


class MappingRead(MappingCreate):
    mapping_id: int
    target_username: str
    created_by: int
    created_at: datetime
    deactivated_by: int | None
    deactivated_at: datetime | None


def run_mapping_action(action, **kwargs):
    try:
        return action(**kwargs)
    except MappingError as error:
        raise HTTPException(error.status, str(error)) from error


@router.get("/employees")
def employees():
    return mappings.list_employees()


@router.get("", response_model=list[MappingRead])
def history(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    return mappings.list_mappings(limit, offset)


@router.post("", response_model=MappingRead, status_code=201)
def create(data: MappingCreate, user: dict = Depends(admin)):
    return run_mapping_action(
        mappings.create_mapping, actor_id=user["user_id"], **data.model_dump()
    )


@router.get("/resolve", response_model=MappingRead)
def resolve(
    employee_id: int = Query(gt=0, le=2147483647),
    asset_id: int = Query(gt=0, le=2147483647)
):
    return run_mapping_action(
        mappings.resolve_identity, employee_id=employee_id, asset_id=asset_id
    )


@router.post("/{mapping_id}/deactivate", response_model=MappingRead)
def deactivate(
    mapping_id: int = Path(gt=0, le=9223372036854775807),
    user: dict = Depends(admin)
):
    return run_mapping_action(
        mappings.deactivate_mapping, mapping_id=mapping_id, actor_id=user["user_id"]
    )
