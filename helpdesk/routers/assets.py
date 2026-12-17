import mysql.connector

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from helpdesk.routers.auth import require_roles
from helpdesk.core.resource_catalog import Resource, resources_for

from helpdesk.schemas.asset import (
    AssetCreate,
    AssetRead
)

from helpdesk.repositories import asset_repository


router = APIRouter(
    prefix="/assets",
    tags=["Application Assets"]
)


@router.post(
    "",
    response_model=AssetRead,
    status_code=201
)
def register_asset(
    data: AssetCreate,
    user: dict = Depends(require_roles("admin"))
):
    try:
        return asset_repository.create_asset(
            data.asset_name,
            data.base_url,
            data.description
        )

    except mysql.connector.IntegrityError as error:

        if error.errno == 1062:
            raise HTTPException(
                status_code=409,
                detail="Asset name already exists"
            )

        raise


@router.get(
    "",
    response_model=list[AssetRead]
)
def read_assets(
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):
    return asset_repository.list_assets(
        include_inactive=user["role"] == "admin"
    )


@router.get(
    "/{asset_id}",
    response_model=AssetRead
)
def read_asset(
    asset_id: int = Path(
        gt=0,
        le=2147483647
    ),
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):
    asset = asset_repository.get_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    if not asset["is_active"] and user["role"] != "admin":
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    return asset


@router.get("/{asset_id}/resources", response_model=list[Resource])
def read_resources(
    asset_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(require_roles("employee", "engineer", "admin"))
):
    """Offer reportable resources without disclosing any user's access."""
    asset = asset_repository.get_asset(asset_id)
    if not asset or not asset["is_active"]:
        raise HTTPException(status_code=404, detail="Active asset not found")
    return list(resources_for(asset["base_url"]))
