from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from helpdesk.routers.auth import require_roles

from helpdesk.repositories import engineer_repository

from helpdesk.schemas.engineer import (
    CategoryRead,
    EngineerRead,
    SpecializationUpdate
)


router = APIRouter(
    tags=["Engineer Management"]
)


@router.get(
    "/incident-categories",
    response_model=list[CategoryRead]
)
def read_categories(
    user: dict = Depends(
        require_roles("employee", "engineer", "admin")
    )
):
    return engineer_repository.list_categories()


@router.get(
    "/engineers",
    response_model=list[EngineerRead]
)
def read_engineers(
    user: dict = Depends(require_roles("admin"))
):
    return engineer_repository.list_engineers()


@router.get(
    "/engineers/eligible/{category_id}",
    response_model=list[EngineerRead]
)
def eligible_engineers(
    category_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(require_roles("admin"))
):

    categories = engineer_repository.list_categories()

    if not any(
        category["category_id"] == category_id
        for category in categories
    ):
        raise HTTPException(
            status_code=404,
            detail="Incident category not found"
        )

    return engineer_repository.find_eligible_engineers(
        category_id
    )


@router.put(
    "/engineers/{engineer_id}/specializations",
    response_model=EngineerRead
)
def update_specializations(
    data: SpecializationUpdate,
    engineer_id: int = Path(gt=0, le=2147483647),
    user: dict = Depends(require_roles("admin"))
):

    try:
        engineer = (
            engineer_repository.replace_specializations(
                engineer_id,
                data.category_ids
            )
        )

    except engineer_repository.UnknownCategoryError:
        raise HTTPException(
            status_code=404,
            detail="One or more categories do not exist"
        )

    if engineer is None:
        raise HTTPException(
            status_code=404,
            detail="Active engineer not found"
        )

    return engineer