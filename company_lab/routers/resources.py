from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Response
)

from company_lab.routers.auth import get_current_user

from company_lab.services.resource_service import (
    get_resource_for_user
)


router = APIRouter(
    prefix="/resources",
    tags=["Protected Resources"]
)


@router.get("/{resource_key}")
def read_resource(
    response: Response,
    resource_key: str = Path(
        min_length=1,
        max_length=100
    ),
    user: dict = Depends(get_current_user)
):
    resource = get_resource_for_user(
        user["user_id"],
        resource_key
    )

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Resource not found"
        )

    if not resource["access_allowed"]:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions"
        )

    # Check whether the resource contains usable data
    content = resource["resource_content"]

    if not content or not content.strip():
        raise HTTPException(
            status_code=503,
            detail="Resource content unavailable"
        )

    response.headers["Cache-Control"] = "no-store"

    return {
        "resource_key": resource["resource_key"],
        "resource_name": resource["resource_name"],
        "content": content
    }